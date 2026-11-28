"""Shared case object (blackboard) and the append-only, hash-chained run log."""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class RunLog:
    """Append-only JSON-lines log. Every entry stores the SHA-256 of the previous
    entry, so any edit or deletion of an old line is detectable with verify()."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)

    def _last_hash(self) -> str:
        last = "0" * 64
        with self.path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    last = json.loads(line)["hash"]
        return last

    def append(self, case_id: str, agent: str, event: str, details: Any) -> None:
        entry = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "case_id": case_id,
            "agent": agent,
            "event": event,
            "details": details,
            "prev_hash": self._last_hash(),
        }
        body = json.dumps(entry, sort_keys=True, default=str)
        entry["hash"] = hashlib.sha256(body.encode()).hexdigest()
        with self.path.open("a", encoding="utf-8") as f:  # "a" = append only
            f.write(json.dumps(entry, default=str) + "\n")

    def verify(self) -> bool:
        prev = "0" * 64
        with self.path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                e = json.loads(line)
                h = e.pop("hash")
                if e["prev_hash"] != prev:
                    return False
                if hashlib.sha256(json.dumps(e, sort_keys=True, default=str).encode()).hexdigest() != h:
                    return False
                prev = h
        return True


@dataclass
class CaseState:
    """The one object every agent reads from and writes to."""

    raw_text: str
    case_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    intake: dict = field(default_factory=dict)
    returning: dict | None = None
    safety: dict = field(default_factory=dict)
    routing: dict = field(default_factory=dict)
    info: dict = field(default_factory=dict)
    appointment: dict = field(default_factory=dict)
    final: dict = field(default_factory=dict)
    status: str = "STARTED"
    trace: list = field(default_factory=list)
