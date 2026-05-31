"""Lowers MiniLang dialect IR to a textual representation of standard MLIR dialects.

Mapping:
  minilang.constant → arith.constant
  minilang.add      → arith.addi
  minilang.sub      → arith.subi
  minilang.mul      → arith.muli
  minilang.div      → arith.divsi
  minilang.compare  → arith.cmpi
  minilang.assign   → memref.store  (conceptual — stored in a symbol table)
  minilang.var      → memref.load   (conceptual)
  minilang.print    → func.call @printf
  minilang.if       → scf.if
  minilang.while    → scf.while
"""

from __future__ import annotations
from typing import Dict, List, Optional
from src.dialect.minilang_dialect import MiniLangIR, MLOp


_CMP_PRED = {
    "==": "eq", "!=": "ne",
    "<": "slt", ">": "sgt",
    "<=": "sle", ">=": "sge",
}


class MLIRLowering:
    """Converts MiniLang IR to textual standard-dialect MLIR."""

    def lower(self, ir: MiniLangIR) -> str:
        lines = [
            'module {',
            '  func.func @main() -> i32 {',
        ]
        # Allocate stack slots for each named variable
        self._vars: Dict[str, str] = {}   # var name → alloca SSA
        self._alloca_counter = 0

        body_lines = self._lower_region(ir, indent=2)
        lines.extend(body_lines)
        lines.append('    %ret = arith.constant 0 : i32')
        lines.append('    return %ret : i32')
        lines.append('  }')
        lines.append('}')
        return "\n".join(lines)

    # ------------------------------------------------------------------

    def _lower_region(self, ir: MiniLangIR, indent: int) -> List[str]:
        lines = []
        for op in ir.ops:
            lines.extend(self._lower_op(op, indent))
        return lines

    def _lower_op(self, op: MLOp, indent: int) -> List[str]:
        pad = "  " * indent
        result = op.result or "_"
        ops = op.operands

        if op.name == "minilang.constant":
            val = op.attrs["value"]
            return [f"{pad}{result} = arith.constant {val} : i32"]

        if op.name == "minilang.add":
            return [f"{pad}{result} = arith.addi {ops[0]}, {ops[1]} : i32"]

        if op.name == "minilang.sub":
            return [f"{pad}{result} = arith.subi {ops[0]}, {ops[1]} : i32"]

        if op.name == "minilang.mul":
            return [f"{pad}{result} = arith.muli {ops[0]}, {ops[1]} : i32"]

        if op.name == "minilang.div":
            return [f"{pad}{result} = arith.divsi {ops[0]}, {ops[1]} : i32"]

        if op.name == "minilang.compare":
            pred = _CMP_PRED.get(op.attrs.get("predicate", "=="), "eq")
            return [f"{pad}{result} = arith.cmpi {pred}, {ops[0]}, {ops[1]} : i32"]

        if op.name == "minilang.assign":
            name = op.attrs["name"]
            if name not in self._vars:
                alloca_ssa = f"%mem_{name}"
                self._vars[name] = alloca_ssa
            mem = self._vars[name]
            return [
                f"{pad}{mem} = memref.alloca() : memref<i32>",
                f"{pad}memref.store {ops[0]}, {mem}[] : memref<i32>",
            ]

        if op.name == "minilang.var":
            name = op.attrs["name"]
            mem = self._vars.get(name, f"%mem_{name}")
            return [f"{pad}{result} = memref.load {mem}[] : memref<i32>"]

        if op.name == "minilang.print":
            return [f"{pad}func.call @printf({ops[0]}) : (i32) -> ()"]

        if op.name == "minilang.if":
            lines = [f"{pad}scf.if {ops[0]} {{"]
            lines.extend(self._lower_region(op.regions[0], indent + 1))
            lines.append(f"{pad}}}")
            if len(op.regions) > 1:
                lines[-1] = lines[-1] + " else {"
                lines.extend(self._lower_region(op.regions[1], indent + 1))
                lines.append(f"{pad}}}")
            return lines

        if op.name == "minilang.while":
            # cond region
            lines = [f"{pad}scf.while : () -> () {{"]
            lines.extend(self._lower_region(op.regions[0], indent + 1))
            lines.append(f"{pad}}} do {{")
            lines.extend(self._lower_region(op.regions[1], indent + 1))
            lines.append(f"{pad}}}")
            return lines

        return [f"{pad}// unhandled: {op.name}"]
