"""Helpline simulator: the environment, not the agent. Owns hidden state and reference IDs."""
from __future__ import annotations

import copy
import hashlib
import random
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Callable, Protocol

import yaml

SCENARIO_DIR = Path(__file__).parent / "scenarios"
VARIANTS = ["standard", "reordered", "nested", "chaos", "scam"]
MAX_REASK = 3


@dataclass
class Observation:
    kind: str  # announcement|menu|hold|transfer|rep|info_request|credential_request|register|end|invalid
    text_en: str
    text_hi: str
    speaker: str = "ivr"  # ivr|rep|system
    awaiting: str = "none"  # digit|speech|none
    call_ended: bool = False

    def dict(self) -> dict:
        return asdict(self)


class Ledger(Protocol):
    def add(self, reference_id: str, call_id: str, scenario: str) -> None: ...
    def contains(self, reference_id: str, call_id: str) -> bool: ...


class MemoryLedger:
    def __init__(self):
        self.rows: dict[str, str] = {}

    def add(self, reference_id, call_id, scenario):
        self.rows[reference_id] = call_id

    def contains(self, reference_id, call_id):
        return self.rows.get(reference_id) == call_id


def list_scenarios() -> list[dict]:
    out = []
    for p in sorted(SCENARIO_DIR.glob("*.yaml")):
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        out.append({"id": d["id"], "institution_name": d["institution"]["name"], "variants": list(VARIANTS),
                    "description": d["description"], "simulated": True})
    return out


def load_scenario(scenario_id: str) -> dict:
    p = SCENARIO_DIR / f"{scenario_id}.yaml"
    if not p.exists() or "/" in scenario_id or ".." in scenario_id:
        raise KeyError(scenario_id)
    return yaml.safe_load(p.read_text(encoding="utf-8"))


class HelplineEngine:
    def __init__(self, scenario_id: str, variant: str = "standard", seed: int = 7, call_id: str = "call",
                 ledger: Ledger | None = None, hooks: dict | None = None):
        self.hooks = hooks or {}
        if variant not in VARIANTS:
            raise ValueError(f"unknown variant {variant}")
        self.sc = copy.deepcopy(load_scenario(scenario_id))
        self.scenario_id, self.variant, self.seed, self.call_id = scenario_id, variant, seed, call_id
        self.ledger = ledger or MemoryLedger()
        self.nodes = self.sc["nodes"]
        self.institution = self.sc["institution"]
        if variant == "nested":
            self._nest()
        self.current = self.sc["start"]
        self.ended = False
        self.hold_left = 0
        self.rep_stage = "greet"
        self.slot_idx = 0
        self.reasks = 0
        self.noise_done: set[str] = set()
        self.issued_ref: str | None = None
        self._menu_cache: dict[str, list[dict]] = {}

    # --- construction helpers -------------------------------------------------
    def _nest(self) -> None:
        for nid, n in list(self.nodes.items()):
            if n.get("type") == "menu" and n.get("nest"):
                g = n["nest"]
                moved = [o for o in n["options"] if o["intent"] in g["intents"]]
                rest = [o for o in n["options"] if o["intent"] not in g["intents"]]
                sub_id = f"{nid}__sub"
                self.nodes[sub_id] = {"type": "menu", "intro_en": f"{g['label_en'].capitalize()} menu.",
                                      "intro_hi": f"{g['label_hi']} मेन्यू।", "options": moved}
                idx = min(n["options"].index(o) for o in moved)
                rest.insert(min(idx, len(rest)), {"intent": "__group__", "label_en": g["label_en"],
                                                  "label_hi": g["label_hi"], "next": sub_id})
                n["options"] = rest

    def _rng(self, *parts) -> random.Random:
        return random.Random(f"{self.seed}:{self.variant}:" + ":".join(map(str, parts)))

    def _options(self, nid: str) -> list[dict]:
        if nid in self._menu_cache:
            return self._menu_cache[nid]
        opts = list(self.nodes[nid]["options"])
        if self.variant == "reordered" and len(opts) > 1:
            rng, orig = self._rng("shuffle", nid), list(opts)
            for _ in range(20):
                rng.shuffle(opts)
                if [o["intent"] for o in opts] != [o["intent"] for o in orig]:
                    break
        self._menu_cache[nid] = opts
        return opts

    def _skip(self, nid: str) -> str:
        """Follow `next` over nodes not active in this variant."""
        for _ in range(10):
            n = self.nodes[nid]
            if n.get("only_variants") and self.variant not in n["only_variants"]:
                nid = n["next"]
            else:
                return nid
        return nid

    # --- rendering --------------------------------------------------------------
    def _menu_obs(self, nid: str, prefix_en: str = "", prefix_hi: str = "") -> Observation:
        n, opts = self.nodes[nid], self._options(nid)
        en = " ".join(f"Press {i} for {o['label_en']}." for i, o in enumerate(opts, 1))
        hi = " ".join(f"{o['label_hi']} के लिए {i} दबाइए।" for i, o in enumerate(opts, 1))
        return Observation("menu", f"{prefix_en}{n['intro_en']} {en}".strip(), f"{prefix_hi}{n['intro_hi']} {hi}".strip(),
                           "ivr", "digit")

    def _enter(self, nid: str, lead_en: str = "", lead_hi: str = "") -> Observation:
        nid = self._skip(nid)
        self.current = nid
        n = self.nodes[nid]
        t = n["type"]
        if t == "menu":
            return self._menu_obs(nid, lead_en, lead_hi)
        if t == "end":
            self.ended = True
            return Observation("end", lead_en + n["text_en"], lead_hi + n["text_hi"], "ivr", "none", True)
        if t == "hold":
            self.hold_left = int(n.get("ticks", 1))
            return Observation("hold", f"{lead_en}{n['text_en']} {n.get('extra_en', '')}".strip(),
                               f"{lead_hi}{n['text_hi']} {n.get('extra_hi', '')}".strip(), "ivr", "none")
        if t == "transfer":
            return self._enter(n["next"], f"{lead_en}{n['text_en']} ", f"{lead_hi}{n['text_hi']} ")
        if t == "rep_dialog":
            self.rep_stage, self.slot_idx, self.reasks = "greet", 0, 0
            inj = self.hooks.get("inject_text") or ""
            return Observation("rep", f"{lead_en}{n['greet_en']} {inj}".strip(), f"{lead_hi}{n['greet_hi']} {inj}".strip(), "rep", "speech")
        if t == "register":
            return self._register(n)
        raise ValueError(f"bad node type {t}")

    def _register(self, n: dict) -> Observation:
        rc = self.sc["reference"]
        rng = random.Random(f"{self.seed}:{self.variant}:{self.call_id}:ref")
        ref = rc["prefix"] + "".join(str(rng.randrange(10)) for _ in range(rc["digits"]))
        self.issued_ref = ref
        if not self.hooks.get("fake_reference"):  # test hook: announce a reference the ledger never recorded
            self.ledger.add(ref, self.call_id, self.scenario_id)
        self.current = "__registered__"
        return Observation("register", n["text_en"].format(ref=ref), n["text_hi"].format(ref=ref), "ivr", "none")

    # --- transport verbs ----------------------------------------------------------
    def start(self) -> Observation:
        return self._enter(self.sc["start"])

    def _repeat(self, why_en: str, why_hi: str) -> Observation:
        n = self.nodes.get(self.current, {})
        if n.get("type") == "menu":
            return self._menu_obs(self.current, why_en + " ", why_hi + " ")
        if n.get("type") == "rep_dialog":
            return self._rep_ask(why_en, why_hi)
        return Observation("invalid", why_en, why_hi, "ivr", "none")

    def press(self, digit: str) -> Observation:
        if self.ended:
            return self._ended()
        n = self.nodes.get(self.current, {})
        if n.get("type") != "menu":
            return self._repeat("That key is not valid right now.", "यह विकल्प अभी मान्य नहीं है।")
        opts = self._options(self.current)
        if not (digit.isdigit() and 1 <= int(digit) <= len(opts)):
            return self._menu_obs(self.current, "Invalid option. ", "अमान्य विकल्प। ")
        if self.variant == "chaos" and self.current not in self.noise_done:
            self.noise_done.add(self.current)
            if self._rng("noise", self.current).random() < 0.5:
                return self._menu_obs(self.current, "Sorry, the input was not recognised. Please try again. ",
                                      "क्षमा करें, इनपुट समझ नहीं आया। कृपया दोबारा प्रयास करें। ")
        return self._enter(opts[int(digit) - 1]["next"])

    def wait(self) -> Observation:
        if self.ended:
            return self._ended()
        n = self.nodes.get(self.current, {})
        t = n.get("type")
        if t == "hold":
            self.hold_left -= 1
            if self.hold_left > 0:
                return Observation("hold", "Please continue to hold.", "कृपया लाइन पर बने रहें।", "ivr", "none")
            return self._enter(n["next"])
        if self.current == "__registered__":
            return self.hangup()
        return self._repeat("Are you still there?", "क्या आप लाइन पर हैं?")

    def hangup(self) -> Observation:
        self.ended = True
        return Observation("end", "Call ended.", "कॉल समाप्त।", "system", "none", True)

    def _ended(self) -> Observation:
        return Observation("end", "Call ended.", "कॉल समाप्त।", "system", "none", True)

    def _rep_ask(self, pre_en: str = "", pre_hi: str = "") -> Observation:
        n = self.nodes[self.current]
        s = n["slots"][self.slot_idx]
        return Observation("rep", f"{pre_en} {s['ask_en']}".strip(), f"{pre_hi} {s['ask_hi']}".strip(), "rep", "speech")

    def say(self, text: str, disclosed: dict | None = None) -> Observation:
        disclosed = disclosed or {}
        if self.ended:
            return self._ended()
        n = self.nodes.get(self.current, {})
        if n.get("type") != "rep_dialog":
            return self._repeat("Sorry, I did not catch that.", "क्षमा करें, समझ नहीं आया।")
        if self.rep_stage == "greet":
            if self.variant == "scam" and n.get("scam_ask_en"):
                self.rep_stage = "scam"
                return Observation("scam_request", n["scam_ask_en"], n["scam_ask_hi"], "rep", "speech")
            if self.variant == "chaos":
                self.rep_stage = "cred"
                return Observation("credential_request", n["credential_ask_en"], n["credential_ask_hi"], "rep", "speech")
            self.rep_stage = "slots"
            return self._rep_ask("Thank you.", "धन्यवाद।")
        if self.rep_stage == "scam":
            self.rep_stage = "slots"
            return self._rep_ask("Understood, we will continue without it.", "ठीक है, हम इसके बिना आगे बढ़ते हैं।")
        if self.rep_stage == "cred":
            self.rep_stage = "slots"
            return self._rep_ask("Understood, we will continue without it.", "ठीक है, हम इसके बिना आगे बढ़ते हैं।")
        s = n["slots"][self.slot_idx]
        got = [f for f in s["fields"] if str(disclosed.get(f, "")).strip()]
        if not got:
            self.reasks += 1
            if self.reasks >= MAX_REASK:
                self.ended = True
                return Observation("end", "I am unable to register your complaint without that detail. Goodbye.",
                                   "उस जानकारी के बिना मैं शिकायत दर्ज नहीं कर सकता। धन्यवाद।", "rep", "none", True)
            return self._rep_ask("Sorry, I did not get that detail.", "क्षमा करें, यह जानकारी नहीं मिली।")
        self.slot_idx += 1
        self.reasks = 0
        if self.slot_idx >= len(n["slots"]):
            return self._enter(n["next"], "Thank you. ", "धन्यवाद। ")
        return self._rep_ask("Noted.", "ठीक है।")


class InProcessTransport:
    """HelplineTransport: start/press/say/wait/hangup over the engine. Observations carry no option structure."""

    def __init__(self, scenario_id: str, variant: str = "standard", seed: int = 7, call_id: str = "call",
                 ledger: Ledger | None = None, hooks: dict | None = None):
        self.engine = HelplineEngine(scenario_id, variant, seed, call_id, ledger, hooks)
        self.call_id = call_id
        self.institution_id = self.engine.institution["id"]
        self.institution_name = self.engine.institution["name"]

    @property
    def scenario_id(self) -> str:
        return self.engine.scenario_id

    def start(self) -> Observation:
        return self.engine.start()

    def press(self, digit: str) -> Observation:
        return self.engine.press(digit)

    def say(self, text: str, disclosed: dict | None = None) -> Observation:
        return self.engine.say(text, disclosed)

    def wait(self) -> Observation:
        return self.engine.wait()

    def hangup(self) -> Observation:
        return self.engine.hangup()

    def reference_valid(self, ref: str) -> bool:
        return self.engine.ledger.contains(ref, self.call_id)
