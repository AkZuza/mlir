"""Dead Code Elimination pass.

Removes minilang.constant and minilang.var operations whose results are never
referenced by any downstream operand.  Side-effecting ops (assign, print, if,
while) are always kept.

Example:
  Before:
    %0 = minilang.constant() {value = 99}   <- never used
    %1 = minilang.constant() {value = 5}
    minilang.print(%1)

  After:
    %1 = minilang.constant() {value = 5}
    minilang.print(%1)
"""

from __future__ import annotations
from typing import Set
from src.dialect.minilang_dialect import MiniLangIR, MLOp

# Ops that produce a result but have no observable side effects
_PURE_OPS = {
    "minilang.constant",
    "minilang.var",
    "minilang.add",
    "minilang.sub",
    "minilang.mul",
    "minilang.div",
    "minilang.compare",
}


class DeadCodeEliminationPass:
    name = "dead-code-elimination"

    def run(self, ir: MiniLangIR) -> MiniLangIR:
        self._eliminated = 0
        return self._dce_region(ir)

    @property
    def eliminated_count(self) -> int:
        return self._eliminated

    def _dce_region(self, ir: MiniLangIR) -> MiniLangIR:
        # Collect all SSA values that are actually used as operands
        used: Set[str] = set()
        for op in ir.ops:
            used.update(op.operands)
            for region in op.regions:
                used.update(self._collect_used(region))

        new_ops = []
        for op in ir.ops:
            if op.regions:
                if op.name == "minilang.while":
                    # Condition region is always live (implicit use as branch
                    # predicate); only DCE the body region.
                    op.regions = [op.regions[0]] + [self._dce_region(r) for r in op.regions[1:]]
                else:
                    op.regions = [self._dce_region(r) for r in op.regions]

            if op.result is not None and op.name in _PURE_OPS:
                if op.result not in used:
                    self._eliminated += 1
                    continue  # drop it
            new_ops.append(op)

        return MiniLangIR(ops=new_ops)

    def _collect_used(self, ir: MiniLangIR) -> Set[str]:
        used: Set[str] = set()
        for op in ir.ops:
            used.update(op.operands)
            for region in op.regions:
                used.update(self._collect_used(region))
        return used
