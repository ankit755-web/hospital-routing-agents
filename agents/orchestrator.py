"""Orchestrator: 'routing with RAG' architecture.
Intake -> Safety Gate (stop if urgent) -> Triage Router (decides the route) -> Information Agent
(RAG for that route) -> Appointment Agent (slots for that route) -> Safety Gate (final check)."""
from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

from .appointment_agent import AppointmentAgent
from .base import DATA_DIR, ROOT
from .info_agent import InformationAgent
from .intake_agent import IntakeAgent
from .router_agent import TriageRouterAgent
from .safety_gate import DISCLAIMER, SafetyGate
from .shared_state import CaseState, RunLog


class HospitalAssistant:
    def __init__(self, data_dir: Path = DATA_DIR, runtime_dir: Path | None = None, log_path: Path | None = None):
        runtime_dir = Path(runtime_dir or ROOT / "runtime")
        runtime_dir.mkdir(parents=True, exist_ok=True)
        self.memory_path = runtime_dir / "records_memory.json"
        if not self.memory_path.exists():  # seed once; the original data file is never modified
            shutil.copy(Path(data_dir) / "records_memory.json", self.memory_path)
        self.log = RunLog(log_path or ROOT / "logs" / "run_log.jsonl")
        self.intake = IntakeAgent(self.memory_path, self.log)
        self.safety = SafetyGate(self.log)
        self.router = TriageRouterAgent(self.log)
        self.info = InformationAgent(Path(data_dir) / "docs", self.log)
        self.appointment = AppointmentAgent(Path(data_dir) / "slots.json", self.memory_path, self.log)
        self.agents = [self.intake, self.safety, self.router, self.info, self.appointment]

    async def run(self, text: str) -> CaseState:
        state = CaseState(raw_text=text)
        self.log.append(state.case_id, "Orchestrator", "case_started", {"chars": len(text)})

        await self.intake.run(state)
        if await self.safety.screen(state):
            msg = state.safety["advisory"] + "\nNo department routing or appointment has been made.\n" + DISCLAIMER
            msg = await self.safety.finalize(state, msg)
            state.status = "URGENT"
            state.final = {"status": "URGENT", "message": msg, "advisory": state.safety["advisory"],
                           "triggered_by": state.safety["hits"], "disclaimer": DISCLAIMER}
            self.log.append(state.case_id, "Orchestrator", "case_stopped_urgent", {"triggered_by": state.safety["hits"]})
            return state

        await self.router.run(state)
        await self.info.run(state)
        await self.appointment.run(state)
        msg = await self.safety.finalize(state, self._compose(state))
        state.status = "ROUTED"
        state.final = {
            "status": "ROUTED", "department": state.routing["department"],
            "intake_instructions": state.info["intake_instructions"], "what_to_bring": state.info["what_to_bring"],
            "offered_slot": state.appointment["offered"], "alternative_slots": state.appointment["alternatives"],
            "returning_patient": state.returning, "low_confidence": state.routing["fallback"],
            "sources": state.info["sources"], "message": msg, "disclaimer": DISCLAIMER,
        }
        self.log.append(state.case_id, "Orchestrator", "case_completed",
                        {"department": state.routing["department"], "slot": state.appointment["offered"]})
        return state

    def run_sync(self, text: str) -> CaseState:
        return asyncio.run(self.run(text))

    @staticmethod
    def _compose(s: CaseState) -> str:
        r, a, i = s.routing, s.appointment, s.info
        L = []
        if s.returning:
            who = s.intake.get("name") or s.returning.get("name") or "patient"
            L.append(f"Welcome back, {who}. On {s.returning['last_visit']} you were routed to "
                     f"{s.returning['last_department']} (concern then: \"{s.returning['last_concern']}\").")
            if s.returning["last_department"] == r["department"]:
                L.append("Your concern matches the same department, so we are offering it again.")
            else:
                L.append(f"Today's concern maps to {r['department']}, which is different from last time.")
        L.append(f"Department: {r['department']}")
        if r["fallback"]:
            L.append(f"Note: {r['note']} Starting with General Medicine; they will guide you to a specialist if needed.")
        L.append("Intake instructions:")
        L += [f"  - {x}" for x in i["intake_instructions"]]
        L.append("What to bring:")
        L += [f"  - {x}" for x in i["what_to_bring"]]
        if a["offered"]:
            alt = f" (other options: {', '.join(a['alternatives'])})" if a["alternatives"] else ""
            L.append(f"Offered slot: {a['offered']}{alt}")
        else:
            L.append("Offered slot: no open slot right now. Please call the OPD helpdesk to join the waiting list.")
        L.append(DISCLAIMER)
        return "\n".join(L)
