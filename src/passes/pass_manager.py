"""Simple pass manager — runs a pipeline of optimization passes over IR."""

from __future__ import annotations
from typing import List
from src.dialect.minilang_dialect import MiniLangIR


class PassManager:
    def __init__(self):
        self._passes = []

    def add_pass(self, p) -> "PassManager":
        self._passes.append(p)
        return self

    def run(self, ir: MiniLangIR) -> MiniLangIR:
        for p in self._passes:
            ir = p.run(ir)
        return ir

    def report(self) -> str:
        lines = ["Pass Pipeline Results:"]
        for p in self._passes:
            name = p.name
            details = []
            if hasattr(p, "folded_count"):
                details.append(f"folded={p.folded_count}")
            if hasattr(p, "eliminated_count"):
                details.append(f"eliminated={p.eliminated_count}")
            suffix = " (" + ", ".join(details) + ")" if details else ""
            lines.append(f"  {name}{suffix}")
        return "\n".join(lines)
