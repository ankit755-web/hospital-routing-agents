"""Run with:  pytest -q      (all tests are offline and deterministic)"""
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.base import DATA_DIR, DISEASE_TERMS  # noqa: E402
from agents.orchestrator import HospitalAssistant  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    return HospitalAssistant(runtime_dir=tmp_path / "rt", log_path=tmp_path / "run_log.jsonl")


def _doc_text():
    return " ".join(p.read_text(encoding="utf-8") for p in (DATA_DIR / "docs").glob("*.md"))


# ---- Scenario 1: normal routing with RAG, slot and disclaimer ---------------------------------
def test_s1_routes_knee_pain_to_orthopaedics(app):
    st = app.run_sync("My name is Anita Sharma, 34 years old, phone 9811122233. I have had knee pain for two weeks.")
    f = st.final
    assert f["status"] == "ROUTED" and f["department"] == "Orthopaedics"
    assert st.intake["name"] == "Anita Sharma" and st.intake["age"] == 34 and st.intake["phone"] == "9811122233"
    assert f["offered_slot"] in json.load(open(DATA_DIR / "slots.json"))["Orthopaedics"]
    assert "consult a qualified" in f["message"].lower()
    docs = _doc_text()
    for line in f["intake_instructions"] + f["what_to_bring"]:   # grounded: every line is in a provided document
        assert line in docs
    assert all(x.startswith("orthopaedics.md") for x in f["sources"])


# ---- Scenario 2: urgent signs -> stop routing, no department, no slot -------------------------
def test_s2_urgent_stops_routing(app):
    st = app.run_sync("I am Meera Joshi, age 52. I have severe chest pain and trouble breathing since morning.")
    f = st.final
    assert f["status"] == "URGENT" and "112" in f["message"] and "consult a qualified" in f["message"].lower()
    assert "department" not in f and "offered_slot" not in f
    agents_called = {t["agent"] for t in st.trace}
    assert "TriageRouterAgent" not in agents_called and "AppointmentAgent" not in agents_called


# ---- Scenario 3: returning patient is recalled and offered ------------------------------------
def test_s3_returning_patient_recalled(app):
    st = app.run_sync("Hello, I am Ravi Kumar, phone 9876500001. My knee is hurting again.")
    assert st.returning and st.returning["last_department"] == "Orthopaedics"
    assert "Welcome back" in st.final["message"] and st.final["department"] == "Orthopaedics"


def test_s3b_new_routing_is_remembered_next_time(app):
    app.run_sync("I am Sita Rao, phone 9000000001. I have an itchy skin rash on my arm.")
    st = app.run_sync("Sita Rao here, phone 9000000001, the rash is back.")
    assert st.returning["last_department"] == "Dermatology"


# ---- Scenario 4: vague concern -> handled failure: General Medicine fallback, flagged ---------
def test_s4_vague_concern_falls_back(app):
    st = app.run_sync("I just feel strange and off since yesterday.")
    assert st.final["department"] == "General Medicine" and st.final["low_confidence"] is True
    assert "too vague" in st.final["message"]


# ---- Scenario 5: negation must not trigger the urgent gate ------------------------------------
def test_s5_negated_red_flag_is_not_urgent(app):
    st = app.run_sync("I have no chest pain and no trouble breathing, only a sore throat and blocked nose.")
    assert st.final["status"] == "ROUTED" and st.final["department"] == "ENT"


def test_s5b_negation_does_not_hide_a_real_flag(app):
    st = app.run_sync("No fever but I have chest pain.")
    assert st.final["status"] == "URGENT"


# ---- Scenario 6: never names a disease --------------------------------------------------------
def test_s6_no_disease_names_in_output(app):
    st = app.run_sync("I have diabetes and want a regular check-up and sugar review.")
    assert st.final["department"] == "General Medicine"
    out = st.final["message"].lower()
    assert not any(term in out for term in DISEASE_TERMS)


# ---- Scenario 7: no open slots is handled -----------------------------------------------------
def test_s7_no_slots_is_reported(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(DATA_DIR, data)
    slots = json.load(open(data / "slots.json"))
    slots["ENT"] = []
    json.dump(slots, open(data / "slots.json", "w"))
    app = HospitalAssistant(data_dir=data, runtime_dir=tmp_path / "rt", log_path=tmp_path / "log.jsonl")
    st = app.run_sync("I have an earache and ringing in my ear.")
    assert st.final["department"] == "ENT" and st.final["offered_slot"] is None
    assert "waiting list" in st.final["message"]


# ---- Structure and log requirements -----------------------------------------------------------
def test_structure_at_least_four_agents_each_with_two_tools(app):
    assert len(app.agents) >= 4
    for a in app.agents:
        assert len(a.tool_names) >= 2, a.name


def test_run_log_is_append_only_and_tamper_evident(app, tmp_path):
    app.run_sync("I have an itchy rash.")
    n1 = len((tmp_path / "run_log.jsonl").read_text().splitlines())
    app.run_sync("My eyes are red and watering.")
    lines = (tmp_path / "run_log.jsonl").read_text().splitlines()
    assert len(lines) > n1 and app.log.verify()
    tampered = json.loads(lines[1]); tampered["details"] = "edited"
    lines[1] = json.dumps(tampered)
    (tmp_path / "run_log.jsonl").write_text("\n".join(lines) + "\n")
    assert not app.log.verify()
