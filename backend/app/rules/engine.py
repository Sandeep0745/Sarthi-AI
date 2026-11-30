"""Rule engine: deadlines and escalation eligibility from the YAML registry. Never claims recovery."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import yaml

REGISTRY = Path(__file__).parent / "registry.yaml"


@lru_cache(maxsize=1)
def load_registry() -> dict:
    return yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))


def add_days(start: date, days: int, day_type: str) -> date:
    if day_type == "calendar":
        return start + timedelta(days=days)
    d, n = start, 0
    while n < days:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return d


def _d(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def evaluate(category: str, fields: dict, registered_at: datetime | str | None = None) -> list[dict]:
    reg_dt = _d(registered_at) or datetime.now(timezone.utc).date()
    out = []
    for r in load_registry()["rules"]:
        if category not in r["applies_to"]:
            continue
        deadline = None
        if r.get("deadline"):
            dl = r["deadline"]
            base = _d(fields.get("txn_date")) if dl["basis"] == "txn_date" else None
            base = base or reg_dt
            deadline = add_days(base, dl["days"], dl["day_type"]).isoformat()
        esc = None
        if r.get("escalation_after_days") is not None:
            esc = add_days(reg_dt, r["escalation_after_days"], "calendar").isoformat()
        comp = r.get("compensation_inr_per_day")
        en = f"{r['conditions']} {r['note_en']}"
        hi = f"{r['conditions_hi']} {r['note_hi']}" if r.get("conditions_hi") else r["note_hi"]
        if comp:
            en += f" If the bank is late, the circular provides compensation of Rs {comp} per day; Sarthi does not claim any money has been or will be recovered."
            hi += f" देरी होने पर सर्कुलर में ₹{comp} प्रति दिन मुआवज़े का प्रावधान है; सारथी यह दावा नहीं करता कि पैसा वापस मिला या मिलेगा।"
        out.append({"rule_id": r["id"], "title": r["title"], "source_url": r["source_url"], "effective_date": str(r["effective_date"]),
                    "verification": r["verification"], "deadline": deadline, "escalation_eligible_after": esc,
                    "required_evidence": r["required_evidence"], "explanation_en": en, "explanation_hi": hi,
                    "reference": r.get("reference"), "compensation_inr_per_day": comp})
    return out


def escalation_rule(category: str) -> dict | None:
    """The registry rule that defines the escalation channel for a category."""
    for r in load_registry()["rules"]:
        if category in r["applies_to"] and r.get("escalation_channel"):
            return r
    return None


def is_escalation_eligible(rules: list[dict], now: date | None = None) -> tuple[bool, str, str | None]:
    now = now or datetime.now(timezone.utc).date()
    dates = [(r["escalation_eligible_after"], r) for r in rules if r.get("escalation_eligible_after")]
    if not dates:
        return False, "No escalation path is defined for this complaint.", None
    after, r = min(dates, key=lambda x: x[0])
    if now > date.fromisoformat(after):
        return True, f"The waiting period ended on {after}.", after
    return False, f"Escalation opens after {after} (the waiting period has not ended).", after
