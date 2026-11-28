"""Intake Agent: turns the patient's free text into a structured intake record and
runs the records-memory check for returning patients."""
from __future__ import annotations

import re
import time
from pathlib import Path

from .base import BaseAgent, load_json
from .shared_state import CaseState, RunLog


NAME_RE = re.compile(r"(?i:my name is|i am|i'm|this is|name[:\-]?)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)")
AGE_RE = re.compile(r"(?i:(\d{1,3})\s*(?:years?|yrs?|yo)(?:\s*old)?\b|\bage[d:\s]+(\d{1,3})\b)")
PHONE_RE = re.compile(r"(?<!\d)(\d{10})(?!\d)")


def make_tools(memory_path: Path):
    def extract_patient_details(text: str) -> dict:
        """Pull name, age and phone number out of the patient's message using patterns."""
        m = NAME_RE.search(text)
        name = m.group(1).strip() if m else None
        m = AGE_RE.search(text)
        age = int(m.group(1) or m.group(2)) if m else None
        m = PHONE_RE.search(text)
        return {"name": name, "age": age, "phone": m.group(1) if m else None}

    def clean_concern(text: str) -> str:
        """Remove greeting, name, age and phone fragments and keep only the described health concern."""
        t = NAME_RE.sub(" ", text)
        t = AGE_RE.sub(" ", t)
        t = re.sub(r"(?i)\b(?:phone|mobile|contact)(?:\s*(?:number|no\.?))?\s*[:\-]?\s*\d{10}", " ", t)
        t = PHONE_RE.sub(" ", t)
        t = re.sub(r"(?i)\b(?:hello|hi|hey|good (?:morning|evening|afternoon))\b[,!]?", " ", t)
        t = re.sub(r"\s+", " ", t)
        t = re.sub(r"(?:\s*[.,;]\s*)+(?=[.,;])", "", t)          # collapse stray punctuation runs
        t = re.sub(r"^[\s.,;]+", "", t).strip()
        return t or text.strip()

    def build_intake_record(details: dict, concern: str) -> dict:
        """Assemble the intake record and list which basic details are still missing."""
        missing = [k for k in ("name", "age", "phone") if not details.get(k)]
        return {
            "intake_id": "INT-" + time.strftime("%Y%m%d%H%M%S"),
            "name": details.get("name"), "age": details.get("age"), "phone": details.get("phone"),
            "concern": concern, "missing_fields": missing,
        }

    def lookup_returning_patient(phone: str) -> dict:
        """Records-memory check: find a returning patient's previous routing by phone number."""
        if not phone or not Path(memory_path).exists():
            return {"found": False}
        rec = load_json(memory_path).get(phone)
        return {"found": True, **rec} if rec else {"found": False}

    return [extract_patient_details, clean_concern, build_intake_record, lookup_returning_patient]


class IntakeAgent(BaseAgent):
    name = "IntakeAgent"
    role = "Collects the patient's concern and basic details into a record; recalls returning patients."

    def __init__(self, memory_path: Path, log: RunLog | None = None):
        super().__init__(make_tools(memory_path), log)

    async def run(self, state: CaseState) -> None:
        details = await self.call_tool(state, "extract_patient_details", text=state.raw_text)
        concern = await self.call_tool(state, "clean_concern", text=state.raw_text)
        state.intake = await self.call_tool(state, "build_intake_record", details=details, concern=concern)
        memo = await self.call_tool(state, "lookup_returning_patient", phone=state.intake["phone"] or "")
        state.returning = memo if memo.get("found") else None
