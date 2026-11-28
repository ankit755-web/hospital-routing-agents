"""Command-line demo: python run_demo.py "my message"  (or run without args for 3 sample cases)."""
import shutil
import sys

from agents.base import ROOT

from agents.orchestrator import HospitalAssistant
from agents.trace import print_trace

SAMPLES = [
    "My name is Anita Sharma, 34 years old, phone 9811122233. I have had knee pain for two weeks, mostly on the stairs.",
    "I am Meera Joshi, age 52. I have severe chest pain and trouble breathing since morning.",
    "Hello, I am Ravi Kumar, phone 9876500001. My knee is hurting again.",
]

if __name__ == "__main__":
    shutil.rmtree(ROOT / "runtime", ignore_errors=True)  # fresh records memory for a repeatable demo
    app = HospitalAssistant()
    for text in ([" ".join(sys.argv[1:])] if len(sys.argv) > 1 else SAMPLES):
        st = app.run_sync(text)
        print("=" * 80, "\nINPUT:", text, "\n")
        print_trace(st)
        print("\nFINAL OUTPUT\n" + st.final["message"], "\n")
