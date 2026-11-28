# Hospital Patient Intake & Department Routing Assistant
CSE476 Agentic AI and Intelligent Automation · CA2 · Group 8 (solo submission) · Framework: **Semantic Kernel** (Python)

A multi-agent **routing and information tool**. It takes a patient's described concern and returns the department, the intake instructions, and an offered slot, or an urgent-care advisory. **It never diagnoses, never names a disease, and always advises consulting a qualified professional.**

## Agent roster (one module each, `agents/`)
| Agent | Role | Tools (plain Python functions) |
|---|---|---|
| `intake_agent.py` | Turns free text into an intake record; returning-patient memory check | `extract_patient_details`, `clean_concern`, `build_intake_record`, `lookup_returning_patient` |
| `safety_gate.py` | Mandatory. Stops routing on urgent signs; final check adds the consult-a-professional line and withholds disease names | `scan_red_flags`, `scan_severity_patterns`, `build_urgent_advisory`, `verify_final_message` |
| `router_agent.py` | Maps the concern to a department (no diagnosis) | `score_departments`, `select_department`, `sanitize_terms` |
| `info_agent.py` | RAG: department intake instructions and what to bring | `retrieve_documents`, `extract_department_sections`, `cite_sources` |
| `appointment_agent.py` | Offers open slots; saves the routing to records memory | `get_available_slots`, `choose_slot`, `save_visit_to_memory` |

Tools are plain functions; Semantic Kernel registers them as a plugin per agent, and agents call them only through `kernel.invoke`, so every call is traced and logged. `orchestrator.py` coordinates the agents.

## Architecture: routing with RAG (`docs/architecture.png`)
`Intake → Safety Gate → Triage Router → Information Agent (RAG) → Appointment Agent → Safety Gate (final)`
**Why it fits:** the Router makes one decision (the department), which selects the route. Only that route's documents (RAG) and slots are then used, so answers stay specific and grounded. The Safety Gate sits *before* routing (urgent signs stop everything) and *after* it (the disclaimer is guaranteed), so safety does not depend on any single agent behaving well. Agents share one `CaseState` object (`shared_state.py`).

## What the memory and retrieval hold
- **RAG corpus** (`data/docs/`): 6 department files (scope, intake instructions, what to bring) and `hospital_policies.md`. Retrieval is TF-IDF cosine over one chunk per section, written in plain Python. Every instruction line in the output is copied from these files, with its source cited.
- **Records memory** (`records_memory.json`, keyed by phone): last department, concern and visit date. A returning patient's prior routing is recalled and offered, and updated after each routing. The seed file is copied to `runtime/` so the original is never changed.
- **Slot calendar** (`slots.json`): open slots per department.

## Failure handled
**Vague or ambiguous concern** ("I feel strange"). No department reaches the minimum score, or two departments tie, so the Router falls back to General Medicine and flags it as low confidence. The patient is told why and that General Medicine will guide them onward. Also handled: no open slots (waiting-list message), and the Information Agent re-retrieves with a larger k if a section is missed.

## Safety rules implemented
Urgent phrases (chest pain, trouble breathing, stroke signs, heavy bleeding, self-harm and similar) and patterns (sudden or crushing pain, severe bleeding) stop routing and advise the Emergency Department or 112. Plain negation ("no chest pain") is ignored, but "no fever but chest pain" is still urgent. Disease names are filtered from the output.

## Run it
```
pip install -r requirements.txt
python run_demo.py            # 3 sample cases with the full trace
pytest -q                     # 11 tests, 7 scenarios, offline
jupyter notebook demo_notebook.ipynb
```
Files: `demo_notebook.ipynb` (prints the multi-agent trace), `docs/architecture.png`, `logs/run_log.jsonl` (append-only, each entry hashes the previous one, `RunLog.verify()` detects edits), `tests/test_hospital_assistant.py`.

*Group-of-three extension (records-memory check) is included.*
