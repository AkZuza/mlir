"""Constant Folding optimization pass.

Replaces arithmetic operations whose operands are both compile-time constants
with a single minilang.constant operation.

Example:
  Before:
    %0 = minilang.constant() {value = 5}
    %1 = minilang.constant() {value = 7}
    %2 = minilang.add(%0, %1)

  After:
    %0 = minilang.constant() {value = 5}    <- kept (may be used elsewhere)
    %1 = minilang.constant() {value = 7}    <- kept
    %2 = minilang.constant() {value = 12}   <- folded
"""

from __future__ import annotations
from typing import Dict, Optional
from src.dialect.minilang_dialect import MiniLangIR, MLOp, ConstantOp


class ConstantFoldingPass:
    name = "constant-folding"

    def run(self, ir: MiniLangIR) -> MiniLangIR:
        self._folded = 0
        result = self._fold_region(ir)
        return result

    @property
    def folded_count(self) -> int:
        return self._folded

    # ------------------------------------------------------------------

    def _fold_region(self, ir: MiniLangIR) -> MiniLangIR:
        constants: Dict[str, int] = {}   # SSA name → constant value
        new_ops = []

        for op in ir.ops:
            # Recurse into sub-regions first
            if op.regions:
                op.regions = [self._fold_region(r) for r in op.regions]

            if op.name == "minilang.constant":
                if op.result is not None:
                    constants[op.result] = op.attrs["value"]
                new_ops.append(op)
                continue

            folded = self._try_fold(op, constants)
            if folded is not None:
                # Map old SSA result to new constant value
                if op.result is not None and folded.result is not None:
                    constants[op.result] = folded.attrs["value"]
                    # Rewrite the result SSA to match original so downstream ops still work
                    folded.result = op.result
                new_ops.append(folded)
                self._folded += 1
            else:
                new_ops.append(op)

        return MiniLangIR(ops=new_ops)

    def _try_fold(self, op: MLOp, constants: Dict[str, int]) -> Optional[MLOp]:
        arith_ops = {
            "minilang.add": lambda a, b: a + b,
            "minilang.sub": lambda a, b: a - b,
            "minilang.mul": lambda a, b: a * b,
            "minilang.div": lambda a, b: a // b,
        }
        if op.name not in arith_ops or len(op.operands) != 2:
            return None
        lhs_name, rhs_name = op.operands
        if lhs_name not in constants or rhs_name not in constants:
            return None
        lhs_val = constants[lhs_name]
        rhs_val = constants[rhs_name]
        if op.name == "minilang.div" and rhs_val == 0:
            return None  # avoid division by zero
        result_val = arith_ops[op.name](lhs_val, rhs_val)
        new_op = ConstantOp(result_val)
        new_op.result = op.result  # preserve SSA name
        return new_op
