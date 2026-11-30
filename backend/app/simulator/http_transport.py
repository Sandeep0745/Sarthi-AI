"""Optional transport to the team-controlled test helpline (backend/testline). HTTP text protocol: no audio crosses
this boundary, so it is described as a test helpline, never as a phone/audio call. The default stays the in-process simulator."""
from __future__ import annotations

import httpx

from app.simulator.engine import Observation


class TransportDropped(RuntimeError):
    """The helpline connection failed mid-call (for example the line dropped)."""


class HttpTransport:
    scenario_id = "testline_upi"

    def __init__(self, call_id: str, base_url: str, variant: str | None = None, client: httpx.Client | None = None):
        self.call_id, self.variant = call_id, variant
        self.client = client or httpx.Client(base_url=base_url, timeout=10.0)
        info = self.client.get("/info").json()
        self.institution_id = info["institution"]["id"]
        self.institution_name = info["institution"]["name"]

    def _post(self, path: str, body: dict | None = None) -> Observation:
        try:
            r = self.client.post(path, json=body or {})
        except httpx.HTTPError as e:
            raise TransportDropped(f"test helpline unreachable: {type(e).__name__}") from e
        if r.status_code != 200:
            raise TransportDropped(f"test helpline connection dropped (HTTP {r.status_code})")
        return Observation(**r.json())

    def start(self) -> Observation:
        return self._post("/calls", {"call_id": self.call_id, "variant": self.variant})

    def press(self, digit: str) -> Observation:
        return self._post(f"/calls/{self.call_id}/press", {"digit": digit})

    def say(self, text: str, disclosed: dict | None = None) -> Observation:
        return self._post(f"/calls/{self.call_id}/say", {"text": text})

    def wait(self) -> Observation:
        return self._post(f"/calls/{self.call_id}/wait")

    def hangup(self) -> Observation:
        try:
            return self._post(f"/calls/{self.call_id}/hangup")
        except TransportDropped:
            return Observation(kind="end", text_en="Call ended.", text_hi="कॉल समाप्त।", speaker="system", call_ended=True)

    def reference_valid(self, ref: str) -> bool:
        r = self.client.get(f"/ledger/{ref}")
        return r.status_code == 200 and r.json().get("call_id") == self.call_id


def testline_references(client: httpx.Client, call_id: str) -> list[str]:
    """The test helpline's own ledger. Raises if it cannot be read (the caller then reports 'uncertain')."""
    r = client.get("/ledger", params={"call_id": call_id})
    r.raise_for_status()
    return r.json()["references"]
