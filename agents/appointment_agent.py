"""Appointment Agent: offers open slots for the routed department and updates records memory."""
from __future__ import annotations

import time
from pathlib import Path

from .base import BaseAgent, load_json
from .shared_state import CaseState, RunLog
import json


def make_tools(slots_path: Path, memory_path: Path):
    def get_available_slots(department: str) -> list:
        """Read the open appointment slots for a department from the slot calendar."""
        return load_json(slots_path).get(department, [])

    def choose_slot(slots: list) -> dict:
        """Offer the earliest open slot and up to two alternatives; report clearly if none are open."""
        ordered = sorted(slots)
        if not ordered:
            return {"offered": None, "alternatives": []}
        return {"offered": ordered[0], "alternatives": ordered[1:3]}

    def save_visit_to_memory(phone: str, name: str, department: str, concern: str) -> dict:
        """Write this routing to records memory so the patient's next visit can recall it (needs a phone number)."""
        if not phone:
            return {"saved": False, "reason": "no phone number given"}
        mem = load_json(memory_path) if Path(memory_path).exists() else {}
        mem[phone] = {"name": name, "last_department": department, "last_concern": concern,
                      "last_visit": time.strftime("%Y-%m-%d")}
        Path(memory_path).parent.mkdir(parents=True, exist_ok=True)
        Path(memory_path).write_text(json.dumps(mem, indent=2), encoding="utf-8")
        return {"saved": True}

    return [get_available_slots, choose_slot, save_visit_to_memory]


class AppointmentAgent(BaseAgent):
    name = "AppointmentAgent"
    role = "Offers available slots for the routed department."

    def __init__(self, slots_path: Path, memory_path: Path, log: RunLog | None = None):
        super().__init__(make_tools(slots_path, memory_path), log)

    async def run(self, state: CaseState) -> None:
        dept = state.routing["department"]
        slots = await self.call_tool(state, "get_available_slots", department=dept)
        state.appointment = await self.call_tool(state, "choose_slot", slots=slots)
        rec = state.intake
        saved = await self.call_tool(state, "save_visit_to_memory", phone=rec.get("phone") or "",
                                     name=rec.get("name") or "", department=dept, concern=rec["concern"])
        state.appointment["memory_saved"] = saved["saved"]
