"""Base class: every agent owns a Semantic Kernel instance with its tools registered
as a plugin, and calls tools only through the kernel (so every call is traced+logged)."""
from __future__ import annotations

import json
import types
from pathlib import Path
from typing import Callable

from semantic_kernel import Kernel
from semantic_kernel.functions import KernelArguments, kernel_function

from .shared_state import CaseState, RunLog

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

DISEASE_TERMS = [
    "diabetes", "diabetic", "cancer", "tumour", "tumor", "asthma", "tuberculosis", "covid", "pneumonia",
    "arthritis", "osteoporosis", "hypertension", "migraine", "typhoid", "dengue", "malaria", "hepatitis",
    "gastritis", "ulcer", "appendicitis", "sinusitis", "tonsillitis", "psoriasis", "glaucoma", "cataract",
    "conjunctivitis", "bronchitis", "influenza", "flu", "infection",
]


def load_json(path: Path):
    with Path(path).open("r", encoding="utf-8") as f:
        return json.load(f)


class BaseAgent:
    name = "BaseAgent"
    role = ""  # one-line role, shown in the trace and README

    def __init__(self, tools: list[Callable], log: RunLog | None = None):
        self.kernel = Kernel()
        self.log = log
        # Tools are plain Python functions; kernel_function only adds metadata.
        decorated = {fn.__name__: kernel_function(name=fn.__name__, description=(fn.__doc__ or "").strip())(fn)
                     for fn in tools}
        self.kernel.add_plugin(types.SimpleNamespace(**decorated), plugin_name=self.name)
        self.tool_names = list(decorated)

    async def call_tool(self, state: CaseState, tool: str, **kwargs):
        fn = self.kernel.get_function(self.name, tool)
        result = await self.kernel.invoke(function=fn, arguments=KernelArguments(**kwargs))
        value = result.value
        state.trace.append({
            "step": len(state.trace) + 1, "agent": self.name, "tool": tool,
            "input": _short(kwargs), "output": _short(value),
        })
        if self.log:
            self.log.append(state.case_id, self.name, f"tool:{tool}", {"input": _short(kwargs), "output": _short(value)})
        return value


def _short(obj, limit: int = 160) -> str:
    text = json.dumps(obj, default=str, ensure_ascii=False)
    return text if len(text) <= limit else text[: limit - 3] + "..."
