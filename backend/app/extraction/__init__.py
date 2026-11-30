from __future__ import annotations

from datetime import date

from app.extraction import rules


class RuleExtractor:
    provider = "rules"

    async def extract(self, text: str, expecting: str | None = None, today: date | None = None, existing_category: str | None = None) -> dict:
        return rules.extract(text, expecting, today, existing_category)
