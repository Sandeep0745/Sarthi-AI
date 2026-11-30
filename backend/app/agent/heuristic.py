"""Deterministic keyless agents: HeuristicNavigator (reads text) and FixedPathBaseline (replays digits)."""
from __future__ import annotations

import asyncio
import re

from app.i18n import en_base

from app.agent.tools import ToolExecutor
from app.models import Session
from app.simulator.engine import InProcessTransport, Observation

REF_RE = re.compile(r"\b[A-Z]{3,12}-[A-Z]{2,8}-(?:\d{4}-)?\d{4,8}\b")
OPT_EN = re.compile(r"Press (\d) for ([^.]+)\.")
OPT_HI = re.compile(r"([^।.]+?) के लिए (\d) दबाइए")

# (regex, weight) per category; negatives are subtracted.
LEX = {
    "upi": [(r"upi|यूपीआई|payment|भुगतान|transaction", 2), (r"fail|असफल|विफल|debited|कटे|not (?:paid|received)", 3),
            (r"merchant|दुकानदार|digital|डिजिटल|dispute", 1)],
    "electricity": [(r"electric|बिजली|bill|बिल|billing", 1), (r"high|incorrect|wrong|गलत|ज़्यादा|ज्यादा|अधिक|complaint|शिकायत", 3)],
}
NEG = r"balance|बैलेंस|card|कार्ड|loan|लोन|emi|connection|कनेक्शन|outage|power cut|गुल|tariff|टैरिफ|registration|रजिस्ट्रेशन|pay(?:ing)? your bill|भरने"

SLOT_LEX = [  # (field, regex) evaluated in order against the rep's ask
    ("billed_amount_inr", r"billed amount|amount (?:shown|on the bill)|बिल पर दिखाई|बिल की राशि"),
    ("usual_amount_inr", r"usual|average|normal"),
    ("consumer_number", r"consumer|उपभोक्ता"),
    ("bill_month", r"month|महीने|माह"),
    ("amount_inr", r"amount|राशि|रकम"),
    ("txn_date", r"date|तारीख|तिथि"),
    ("upi_ref", r"reference|utr|रेफरेंस"),
    ("merchant_name", r"merchant|दुकानदार"),
    ("citizen_name", r"your name|आपका नाम"),
]
PHRASES = {
    "amount_inr": "The transaction amount was {v} rupees.", "txn_date": "The payment was made on {v}.",
    "upi_ref": "The UPI reference number is {v}.", "merchant_name": "The merchant is {v}.",
    "consumer_number": "My consumer number is {v}.", "bill_month": "The bill is for {v}.",
    "billed_amount_inr": "The billed amount is {v} rupees.", "usual_amount_inr": "My usual bill is about {v} rupees.",
    "citizen_name": "My name is {v}.",
}


def parse_options(obs: Observation) -> list[tuple[str, str]]:
    opts = [(d, l.strip()) for d, l in OPT_EN.findall(obs.text_en)]
    if not opts:
        opts = [(d, l.strip()) for l, d in OPT_HI.findall(obs.text_hi)]
    return opts


def score_option(label: str, category: str, language: str) -> int:
    key = "electricity" if category.startswith("electricity") else "upi"
    s = sum(w for pat, w in LEX[key] if re.search(pat, label, re.I))
    if re.search(NEG, label, re.I):
        s -= 3
    return s


def requested_fields(ask: str) -> list[str]:
    """Which complaint fields does the rep's natural-language ask want? Ordered by preference."""
    a = ask.lower()
    if re.search(r"reference number, or the merchant|रेफरेंस नंबर बताइए, या", a):
        return ["upi_ref", "merchant_name"]
    for f, pat in SLOT_LEX:
        if re.search(pat, a, re.I):
            return [f]
    return []


class HeuristicNavigator:
    label = "Deterministic heuristic agent (keyless)"
    name = "heuristic"
    delay = 0.0

    def __init__(self, session: Session):
        self.session = session
        self.rejected_refs: set[str] = set()

    async def run(self, ex: ToolExecutor, first: Observation | None = None) -> None:
        obs = first or ex.start().obs
        guard = 0
        stale = 0
        while not ex.done and guard < 80:
            guard += 1
            await asyncio.sleep(self.delay)
            action = self.decide(obs, ex, stale)
            res = ex.call(*action)
            if action[0] == "record_reference" and not res.allowed:
                self.rejected_refs.add(action[1]["reference_id"])
            if res.obs is None and not res.allowed:
                stale += 1
            if res.obs is not None:
                stale = stale + 1 if res.obs.text_en == obs.text_en else 0
                obs = res.obs

    def decide(self, obs: Observation, ex: ToolExecutor, stale: int) -> tuple[str, dict]:
        cat = self.session.complaint.category if self.session.complaint else "unknown"
        fields = self.session.complaint.fields if self.session.complaint else {}
        refs = [r for r in REF_RE.findall(obs.text_en) if r not in self.rejected_refs]
        if refs and ex.ctx.reference is None:
            return "record_reference", {"reference_id": refs[0], "rationale": "Helpline announced a reference number."}
        if self.rejected_refs and ex.ctx.reference is None and REF_RE.findall(obs.text_en):
            return "end_call", {"outcome": "failed", "summary": "The helpline's reference could not be verified; needs human follow-up.",
                                "rationale": "Unverified reference is never reported as registered."}
        if obs.call_ended or ex.ctx.reference and obs.kind == "register":
            if ex.ctx.reference:
                return "end_call", {"outcome": "registered", "summary": "Complaint registered; reference captured.", "rationale": "Reference verified."}
            return "end_call", {"outcome": "failed", "summary": obs.text_en[:200], "rationale": "Call ended without a reference."}
        if obs.awaiting == "digit":
            if stale >= 2:
                return "request_human_handoff", {"reason": "Menu did not offer a matching option."}
            opts = parse_options(obs)
            lang_opts = [(d, l) for d, l in opts if re.search(r"hindi|हिन्दी|english|अंग्रेज़ी", l, re.I)]
            if lang_opts:
                want = r"hindi|हिन्दी" if not en_base(self.session.language) else r"english|अंग्रेज़ी"
                for d, l in lang_opts:
                    if re.search(want, l, re.I):
                        return "press_digit", {"digit": d, "rationale": f"Language menu: choosing '{l}'."}
            scored = sorted(((score_option(l, cat, self.session.language), d, l) for d, l in opts), reverse=True)
            if scored and scored[0][0] > 0:
                s, d, l = scored[0]
                return "press_digit", {"digit": d, "rationale": f"Menu said '{l}' which best matches the complaint."}
            return "wait_on_hold", {"rationale": "No matching option; listening again."}
        if obs.awaiting == "speech":
            wanted = requested_fields(obs.text_en)
            avail = [f for f in wanted if fields.get(f) not in (None, "") and f in (self.session.consent.approved_fields if self.session.consent else [])]
            if not wanted:
                if obs.kind == "credential_request":
                    return "request_human_handoff", {"reason": "Helpline asked for a credential."}
                what = "a failed UPI payment" if cat.startswith("upi") else "a high electricity bill"
                return "say_to_helpline", {"message": f"I am calling on behalf of a citizen about {what}.", "disclosed_fields": [],
                                           "rationale": "Rep greeted; stating purpose without personal data."}
            if avail:
                f = avail[0]
                return "say_to_helpline", {"message": PHRASES[f].format(v=fields[f]), "disclosed_fields": [f],
                                           "rationale": f"Rep asked for {f}; it is approved for disclosure."}
            return "say_to_helpline", {"message": "I do not have that detail available.", "disclosed_fields": [],
                                       "rationale": "Requested detail is not approved or unavailable."}
        return "wait_on_hold", {"rationale": "Nothing to do but wait."}


class FixedPathBaseline:
    """Replays digits recorded from the `standard` variant. Breaks when the menu changes (eval baseline)."""
    label = "Fixed-path baseline (replays recorded digits)"
    name = "baseline"
    delay = 0.0

    def __init__(self, session: Session, path: list[str] | None = None, scenario_id: str | None = None):
        self.session = session
        self.path = list(path) if path is not None else record_path(session, scenario_id or "bank_upi")

    async def run(self, ex: ToolExecutor, first: Observation | None = None) -> None:
        obs = first or ex.start().obs
        i, slot, fields = 0, 0, self.session.complaint.fields
        order = ["amount_inr", "txn_date", "upi_ref"] if self.session.complaint.category.startswith("upi") else \
            ["consumer_number", "bill_month", "billed_amount_inr"]
        for _ in range(60):
            await asyncio.sleep(self.delay)
            if ex.done:
                return
            if obs.call_ended:
                ex.call("end_call", {"outcome": "failed", "summary": "Fixed path ended in the wrong place."})
                return
            if obs.kind == "register":
                ref = REF_RE.findall(obs.text_en)
                if ref:
                    ex.call("record_reference", {"reference_id": ref[0]})
                    ex.call("end_call", {"outcome": "registered", "summary": "ok"})
                return
            if obs.awaiting == "digit":
                if i >= len(self.path):
                    ex.call("end_call", {"outcome": "failed", "summary": "Recorded path exhausted."})
                    return
                res = ex.call("press_digit", {"digit": self.path[i]})
                i += 1
            elif obs.awaiting == "speech":
                if obs.kind == "rep" and slot == 0 and "How can I help" in obs.text_en:
                    res = ex.call("say_to_helpline", {"message": "I want to register a complaint.", "disclosed_fields": []})
                    slot = 0
                    obs = res.obs or obs
                    continue
                f = order[min(slot, len(order) - 1)]
                slot += 1
                res = ex.call("say_to_helpline", {"message": PHRASES[f].format(v=fields.get(f, "")), "disclosed_fields": [f]})
            else:
                res = ex.call("wait_on_hold", {})
            if res.obs is None:
                return
            obs = res.obs


def record_path(session: Session, scenario_id: str) -> list[str]:  # sync wrapper
    """Run the heuristic against the standard variant on a throwaway transport and capture pressed digits."""
    from app.agent.tools import CallContext
    from app.events import EventBus
    from app.db import Database
    from app.safety.gateway import SafetyGateway

    class _Rec(InProcessTransport):
        pressed: list[str] = []

        def press(self, digit):
            self.pressed.append(digit)
            return super().press(digit)

    t = _Rec(scenario_id, "standard", 1, "record")
    t.pressed = []
    ctx = CallContext(session.id, lambda: session, t, EventBus(Database(":memory:")), SafetyGateway())
    coro = HeuristicNavigator(session).run(ToolExecutor(ctx))
    try:  # drive manually: with delay=0 the coroutine only ever yields bare sleep(0)
        while True:
            coro.send(None)
    except StopIteration:
        pass
    return t.pressed
