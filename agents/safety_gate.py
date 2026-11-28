"""Safety Gate: mandatory. Runs BEFORE routing (stops on urgent signs) and AFTER the
answer is assembled (guarantees the consult-a-professional line and no disease names)."""
from __future__ import annotations

import re

from .base import DATA_DIR, DISEASE_TERMS, BaseAgent, load_json
from .shared_state import CaseState, RunLog

DISCLAIMER = ("This is a routing and information service only, not a medical opinion or diagnosis. "
              "Please consult a qualified doctor about your condition.")
URGENT_ADVICE = ("Some of what you described may need urgent attention. Please do NOT wait for an OPD appointment: "
                 "go to the nearest Emergency Department in person now, or call the emergency number 112. "
                 "If possible, ask someone to accompany you.")


def make_tools():
    flags = load_json(DATA_DIR / "red_flags.json")

    def scan_red_flags(text: str) -> dict:
        """Find urgent-sounding phrases (chest pain, trouble breathing, stroke signs, heavy bleeding...), ignoring plainly negated ones like 'no chest pain'."""
        low = text.lower().replace("\u2019", "'")
        neg = re.compile(r"\b(?:no|without|denies|never had|not having|free of)\s+(?:any\s+|a\s+|much\s+)?$")
        hits = []
        for phrase in flags["red_flag_phrases"]:
            for m in re.finditer(re.escape(phrase), low):
                if neg.search(low[max(0, m.start() - 20): m.start()]):
                    continue  # plainly negated: "no chest pain"
                hits.append(phrase)
                break
        return {"hits": hits, "urgent": bool(hits)}

    def scan_severity_patterns(text: str) -> dict:
        """Catch urgent wording not on the phrase list: sudden/crushing pain or numbness, severe bleeding, severe chest or abdominal pain."""
        low = text.lower()
        pats = [
            r"\b(?:sudden|crushing|excruciating)\b[^.]{0,20}\b(?:pain|weakness|numbness|headache|vision loss)\b",
            r"\b(?:severe|heavy|uncontrolled)\b[^.]{0,15}\bbleeding\b",
            r"\bsevere\b[^.]{0,15}\b(?:chest|abdominal|stomach|belly)\b",
        ]
        for pat in pats:
            m = re.search(pat, low)
            if m:
                return {"hits": [m.group(0)], "urgent": True}
        return {"hits": [], "urgent": False}

    def build_urgent_advisory(hits: list) -> dict:
        """Create the urgent-care advisory shown instead of any routing."""
        return {"advisory": URGENT_ADVICE, "disclaimer": DISCLAIMER, "triggered_by": hits}

    def verify_final_message(message: str) -> dict:
        """Final check: add the consult-a-professional line if missing, and withhold any disease names."""
        fixed = message
        removed = []
        for term in DISEASE_TERMS:
            if re.search(rf"\b{re.escape(term)}\b", fixed, re.I):
                removed.append(term)
                fixed = re.sub(rf"\b{re.escape(term)}\b", "[withheld]", fixed, flags=re.I)
        if "consult a qualified" not in fixed.lower():
            fixed = fixed.rstrip() + "\n" + DISCLAIMER
        return {"message": fixed, "disease_terms_withheld": removed, "disclaimer_present": True}

    return [scan_red_flags, scan_severity_patterns, build_urgent_advisory, verify_final_message]


class SafetyGate(BaseAgent):
    name = "SafetyGate"
    role = "Stops routing and advises immediate in-person care on urgent signs; always adds consult-a-professional."

    def __init__(self, log: RunLog | None = None):
        super().__init__(make_tools(), log)

    async def screen(self, state: CaseState) -> bool:
        """Returns True if urgent (routing must stop)."""
        text = state.raw_text
        a = await self.call_tool(state, "scan_red_flags", text=text)
        b = await self.call_tool(state, "scan_severity_patterns", text=text)
        hits = a["hits"] + b["hits"]
        urgent = bool(hits)
        state.safety = {"urgent": urgent, "hits": hits}
        if urgent:
            adv = await self.call_tool(state, "build_urgent_advisory", hits=hits)
            state.safety.update(adv)
        return urgent

    async def finalize(self, state: CaseState, message: str) -> str:
        res = await self.call_tool(state, "verify_final_message", message=message)
        state.safety["disease_terms_withheld"] = res["disease_terms_withheld"]
        return res["message"]
