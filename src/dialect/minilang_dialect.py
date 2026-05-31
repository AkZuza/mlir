"""Custom MiniLang dialect — an in-process IR that mirrors xDSL/MLIR structure.

This module implements a lightweight SSA-based IR that represents the same
concepts as a real xDSL dialect, but without requiring xDSL to be installed.
When xDSL is available (see dialect_xdsl.py), the compiler uses the real
xDSL Operations and Attributes instead.

Operation format printed as textual IR:
  %<result> = minilang.<op> [operands] [attrs]
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Value / SSA
# ---------------------------------------------------------------------------

_ssa_counter = 0


def fresh_ssa() -> str:
    global _ssa_counter
    name = f"%{_ssa_counter}"
    _ssa_counter += 1
    return name


def reset_ssa() -> None:
    global _ssa_counter
    _ssa_counter = 0


# ---------------------------------------------------------------------------
# Base Operation
# ---------------------------------------------------------------------------

@dataclass
class MLOp:
    name: str                          # e.g. "minilang.add"
    result: Optional[str]              # SSA value produced, or None
    operands: List[str]                # SSA value names consumed
    attrs: Dict[str, Any]              # compile-time attributes
    regions: List["MiniLangIR"] = field(default_factory=list)  # nested regions

    def to_text(self, indent: int = 0) -> str:
        pad = "  " * indent
        lhs = f"{self.result} = " if self.result else ""
        ops = ", ".join(self.operands) if self.operands else ""
        attr_parts = [f'{k} = {v!r}' for k, v in self.attrs.items()]
        attrs = " {" + ", ".join(attr_parts) + "}" if attr_parts else ""
        body = ""
        if self.regions:
            blocks = []
            for region in self.regions:
                blocks.append(" {\n" + region.to_text(indent + 1) + "\n" + pad + "}")
            body = "".join(blocks)
        return f"{pad}{lhs}{self.name}({ops}){attrs}{body}"


# ---------------------------------------------------------------------------
# Concrete Operations
# ---------------------------------------------------------------------------

def ConstantOp(value: int) -> MLOp:
    return MLOp("minilang.constant", fresh_ssa(), [], {"value": value})


def AddOp(lhs: str, rhs: str) -> MLOp:
    return MLOp("minilang.add", fresh_ssa(), [lhs, rhs], {})


def SubOp(lhs: str, rhs: str) -> MLOp:
    return MLOp("minilang.sub", fresh_ssa(), [lhs, rhs], {})


def MulOp(lhs: str, rhs: str) -> MLOp:
    return MLOp("minilang.mul", fresh_ssa(), [lhs, rhs], {})


def DivOp(lhs: str, rhs: str) -> MLOp:
    return MLOp("minilang.div", fresh_ssa(), [lhs, rhs], {})


def VarOp(name: str) -> MLOp:
    return MLOp("minilang.var", fresh_ssa(), [], {"name": name})


def AssignOp(var_name: str, val: str) -> MLOp:
    return MLOp("minilang.assign", None, [val], {"name": var_name})


def PrintOp(val: str) -> MLOp:
    return MLOp("minilang.print", None, [val], {})


def CompareOp(op: str, lhs: str, rhs: str) -> MLOp:
    return MLOp("minilang.compare", fresh_ssa(), [lhs, rhs], {"predicate": op})


def IfOp(cond: str, then_region: "MiniLangIR",
         else_region: Optional["MiniLangIR"] = None) -> MLOp:
    regions = [then_region] + ([else_region] if else_region else [])
    return MLOp("minilang.if", None, [cond], {}, regions=regions)


def WhileOp(cond_region: "MiniLangIR", body_region: "MiniLangIR") -> MLOp:
    return MLOp("minilang.while", None, [], {}, regions=[cond_region, body_region])


# ---------------------------------------------------------------------------
# IR container (analogous to MLIR Module / Block)
# ---------------------------------------------------------------------------

@dataclass
class MiniLangIR:
    ops: List[MLOp] = field(default_factory=list)

    def append(self, op: MLOp) -> MLOp:
        self.ops.append(op)
        return op

    def to_text(self, indent: int = 0) -> str:
        return "\n".join(op.to_text(indent) for op in self.ops)

    def op_count(self) -> int:
        count = len(self.ops)
        for op in self.ops:
            for region in op.regions:
                count += region.op_count()
        return count


# ---------------------------------------------------------------------------
# Dialect descriptor (metadata — mirrors xDSL Dialect class)
# ---------------------------------------------------------------------------

class MiniLangDialect:
    name = "minilang"
    ops = [
        "minilang.constant",
        "minilang.add",
        "minilang.sub",
        "minilang.mul",
        "minilang.div",
        "minilang.var",
        "minilang.assign",
        "minilang.print",
        "minilang.compare",
        "minilang.if",
        "minilang.while",
    ]

    @classmethod
    def describe(cls) -> str:
        lines = [f"Dialect: {cls.name}", "Operations:"]
        for op in cls.ops:
            lines.append(f"  {op}")
        return "\n".join(lines)
