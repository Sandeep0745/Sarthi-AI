"""Persisted, redacted event log + live fan-out for SSE."""
from __future__ import annotations

import asyncio
import json
import threading

from app.db import Database, dumps
from app.models import AgentEvent
from app.safety.redact import redact, redact_data
from app.util import now_iso


class EventBus:
    def __init__(self, db: Database):
        self.db = db
        self.subs: dict[str, list[asyncio.Queue]] = {}
        self._lock = threading.Lock()

    def emit(self, session_id: str, type: str, actor: str, text: str, text_hi: str | None = None, data: dict | None = None,
             audio_url: str | None = None, simulated: bool = True) -> AgentEvent:
        with self._lock:
            row = self.db.one("SELECT COALESCE(MAX(seq),0)+1 AS n FROM events WHERE session_id=?", (session_id,))
            ev = AgentEvent(seq=row["n"], ts=now_iso(), type=type, actor=actor, text=redact(text),
                            text_hi=redact(text_hi) if text_hi else None, data=redact_data(data) if data else None,
                            audio_url=audio_url, simulated=simulated)
            self.db.execute("INSERT INTO events(session_id,seq,ts,data) VALUES(?,?,?,?)",
                            (session_id, ev.seq, ev.ts, dumps(ev.model_dump())))
        for q in list(self.subs.get(session_id, [])):
            q.put_nowait(ev)
        return ev

    def history(self, session_id: str, after: int = 0) -> list[AgentEvent]:
        rows = self.db.all("SELECT data FROM events WHERE session_id=? AND seq>? ORDER BY seq", (session_id, after))
        return [AgentEvent(**json.loads(r["data"])) for r in rows]

    def subscribe(self, session_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self.subs.setdefault(session_id, []).append(q)
        return q

    def unsubscribe(self, session_id: str, q: asyncio.Queue) -> None:
        if q in self.subs.get(session_id, []):
            self.subs[session_id].remove(q)
