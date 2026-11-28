"""Information Agent: RAG over the hospital document set (data/docs/*.md).
Retrieval is TF-IDF + cosine similarity written in plain Python, so every answer is traceable to a file."""
from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

from .base import BaseAgent
from .shared_state import CaseState, RunLog

STOP = set("the a an and or of to in on for is are be at by with if any your you it as from this that do not".split())


def _tok(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP]


def load_chunks(docs_dir: Path) -> list[dict]:
    """Split each markdown file into one chunk per '## ' section; the doc title is prepended so the department name is searchable."""
    chunks = []
    for f in sorted(Path(docs_dir).glob("*.md")):
        raw = f.read_text(encoding="utf-8")
        title = raw.splitlines()[0].lstrip("# ").strip()
        parts = re.split(r"(?m)^## ", raw)
        scope_part = parts[0].split("\n", 1)[1] if "\n" in parts[0] else ""
        if scope_part.strip():
            chunks.append({"source": f.name, "department": _dept(title), "section": "Scope", "text": scope_part.strip()})
        for p in parts[1:]:
            head, _, body = p.partition("\n")
            chunks.append({"source": f.name, "department": _dept(title), "section": head.strip(), "text": body.strip()})
    for c in chunks:
        c["index_text"] = f'{c["department"]} {c["section"]} {c["text"]}'
    return chunks


def _dept(title: str) -> str:
    t = title.replace("Department:", "").strip()
    t = re.sub(r"\s*\(.*\)", "", t)  # "ENT (Ear, Nose and Throat)" -> "ENT"
    return t


def make_tools(docs_dir: Path):
    chunks = load_chunks(docs_dir)
    df = Counter(w for c in chunks for w in set(_tok(c["index_text"])))
    n = len(chunks)

    def vec(tokens):
        tf = Counter(tokens)
        return {w: (1 + math.log(c)) * math.log((n + 1) / (df.get(w, 0) + 1) + 1) for w, c in tf.items()}

    def cos(a, b):
        num = sum(a[w] * b.get(w, 0) for w in a)
        den = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
        return num / den if den else 0.0

    doc_vecs = [vec(_tok(c["index_text"])) for c in chunks]

    def retrieve_documents(query: str, k: int = 6) -> list:
        """Rank hospital document sections against the query (TF-IDF cosine) and return the top k with their source file."""
        q = vec(_tok(query))
        ranked = sorted(range(n), key=lambda i: cos(q, doc_vecs[i]), reverse=True)[:k]
        return [{"source": chunks[i]["source"], "department": chunks[i]["department"], "section": chunks[i]["section"],
                 "text": chunks[i]["text"], "score": round(cos(q, doc_vecs[i]), 3)} for i in ranked]

    def extract_department_sections(retrieved: list, department: str) -> dict:
        """From the retrieved sections, keep only the routed department's 'Intake instructions' and 'What to bring' lists."""
        out = {"intake_instructions": [], "what_to_bring": [], "found": False}
        for c in retrieved:
            if c["department"] != department:
                continue
            lines = [ln.lstrip("- ").strip() for ln in c["text"].splitlines() if ln.strip().startswith("-")]
            if c["section"].lower().startswith("intake"):
                out["intake_instructions"] = lines
            elif c["section"].lower().startswith("what to bring"):
                out["what_to_bring"] = lines
        out["found"] = bool(out["intake_instructions"] and out["what_to_bring"])
        return out

    def cite_sources(retrieved: list, department: str) -> list:
        """List the document sections the answer was taken from, so each fact is traceable."""
        return sorted({f'{c["source"]} > {c["section"]}' for c in retrieved if c["department"] == department})

    return [retrieve_documents, extract_department_sections, cite_sources]


class InformationAgent(BaseAgent):
    name = "InformationAgent"
    role = "Retrieves the department's intake instructions and what to bring (RAG over the hospital info set)."

    def __init__(self, docs_dir: Path, log: RunLog | None = None):
        super().__init__(make_tools(docs_dir), log)

    async def run(self, state: CaseState) -> None:
        dept = state.routing["department"]
        query = f"{dept} intake instructions what to bring"
        for k in (6, 12):  # self-correct once: widen retrieval if the first pass missed a section
            retrieved = await self.call_tool(state, "retrieve_documents", query=query, k=k)
            sections = await self.call_tool(state, "extract_department_sections", retrieved=retrieved, department=dept)
            if sections["found"]:
                break
        sources = await self.call_tool(state, "cite_sources", retrieved=retrieved, department=dept)
        state.info = {**sections, "sources": sources, "retrieval_k": k}
