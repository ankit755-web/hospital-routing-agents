"""Triage Router Agent: maps the described concern to a department. Never names a disease."""
from __future__ import annotations

import re

from .base import DATA_DIR, DISEASE_TERMS, BaseAgent, load_json
from .shared_state import CaseState, RunLog

FALLBACK = "General Medicine"


def make_tools():
    keywords = load_json(DATA_DIR / "department_keywords.json")

    def score_departments(concern: str) -> dict:
        """Score every department by weighted keyword matches (whole words) in the concern."""
        low = concern.lower()
        scores, matched = {}, {}
        for dept, kws in keywords.items():
            total, terms = 0, []
            for kw, w in kws.items():
                if re.search(rf"\b{re.escape(kw)}s?\b", low):
                    total += w
                    terms.append(kw)
            scores[dept], matched[dept] = total, terms
        return {"scores": scores, "matched": matched}

    def select_department(scores: dict) -> dict:
        """Pick the top department. If nothing matches, or two departments tie, fall back to General Medicine and flag low confidence."""
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        (top, s1), (_, s2) = ranked[0], ranked[1]
        if s1 < 3:
            return {"department": FALLBACK, "confidence": "low", "fallback": True, "note": "Concern was too vague to match a specialty."}
        if s1 == s2:
            return {"department": FALLBACK, "confidence": "low", "fallback": True, "note": "Concern touches more than one specialty."}
        return {"department": top, "confidence": "high" if s1 - s2 >= 3 else "medium", "fallback": False, "note": ""}

    def sanitize_terms(terms: list) -> list:
        """Remove any disease names from the terms we are allowed to show, so the output never names a disease."""
        bad = set(DISEASE_TERMS)
        return [t for t in terms if not any(b in t.lower() for b in bad)]

    return [score_departments, select_department, sanitize_terms]


class TriageRouterAgent(BaseAgent):
    name = "TriageRouterAgent"
    role = "Maps the concern to the correct department. Routing only; never names a disease."

    def __init__(self, log: RunLog | None = None):
        super().__init__(make_tools(), log)

    async def run(self, state: CaseState) -> None:
        sc = await self.call_tool(state, "score_departments", concern=state.intake["concern"])
        pick = await self.call_tool(state, "select_department", scores=sc["scores"])
        terms = await self.call_tool(state, "sanitize_terms", terms=sc["matched"].get(pick["department"], []))
        state.routing = {**pick, "scores": sc["scores"], "matched_terms": terms}
