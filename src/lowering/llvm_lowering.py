"""Lowers MiniLang dialect IR to LLVM IR text.

This module generates complete, valid LLVM IR that can be fed directly to
llc or lli.  It implements a simple single-pass code generation strategy:
  - All variables are stack-allocated (alloca + store/load).
  - Arithmetic maps directly to LLVM integer instructions.
  - print() calls an externally declared printf with a "%d\n" format string.
  - if/while lower to LLVM basic blocks with br / cond_br.
"""

from __future__ import annotations
from typing import Dict, List
from src.dialect.minilang_dialect import MiniLangIR, MLOp


class LLVMLowering:
    def __init__(self):
        self._lines: List[str] = []
        self._vars: Dict[str, str] = {}    # var name → alloca name (%var.x)
        self._bb_counter = 0
        self._tmp_counter = 0

    def lower(self, ir: MiniLangIR) -> str:
        self._lines = []
        self._vars = {}
        self._bb_counter = 0
        self._tmp_counter = 0

        self._emit('; MiniLang Compiler — LLVM IR output')
        self._emit('@.fmt = private unnamed_addr constant [4 x i8] c"%d\\0A\\00"')
        self._emit('declare i32 @printf(i8* nocapture, ...)')
        self._emit('')
        self._emit('define i32 @main() {')
        self._emit('entry:')
        self._lower_region(ir)
        self._emit('  ret i32 0')
        self._emit('}')
        return "\n".join(self._lines)

    # ------------------------------------------------------------------

    def _emit(self, line: str) -> None:
        self._lines.append(line)

    def _fresh_tmp(self) -> str:
        name = f"%t{self._tmp_counter}"
        self._tmp_counter += 1
        return name

    def _fresh_label(self, prefix: str = "bb") -> str:
        name = f"{prefix}{self._bb_counter}"
        self._bb_counter += 1
        return name

    def _lower_region(self, ir: MiniLangIR) -> None:
        # SSA map: dialect SSA name → LLVM SSA name (they may differ after folding)
        ssa: Dict[str, str] = {}

        for op in ir.ops:
            self._lower_op(op, ssa)

    def _lower_op(self, op: MLOp, ssa: Dict[str, str]) -> None:
        def resolve(name: str) -> str:
            return ssa.get(name, name)

        if op.name == "minilang.constant":
            tmp = self._fresh_tmp()
            val = op.attrs["value"]
            self._emit(f"  {tmp} = add i32 0, {val}")
            if op.result:
                ssa[op.result] = tmp

        elif op.name == "minilang.add":
            tmp = self._fresh_tmp()
            self._emit(f"  {tmp} = add i32 {resolve(op.operands[0])}, {resolve(op.operands[1])}")
            if op.result:
                ssa[op.result] = tmp

        elif op.name == "minilang.sub":
            tmp = self._fresh_tmp()
            self._emit(f"  {tmp} = sub i32 {resolve(op.operands[0])}, {resolve(op.operands[1])}")
            if op.result:
                ssa[op.result] = tmp

        elif op.name == "minilang.mul":
            tmp = self._fresh_tmp()
            self._emit(f"  {tmp} = mul i32 {resolve(op.operands[0])}, {resolve(op.operands[1])}")
            if op.result:
                ssa[op.result] = tmp

        elif op.name == "minilang.div":
            tmp = self._fresh_tmp()
            self._emit(f"  {tmp} = sdiv i32 {resolve(op.operands[0])}, {resolve(op.operands[1])}")
            if op.result:
                ssa[op.result] = tmp

        elif op.name == "minilang.compare":
            pred_map = {
                "==": "eq", "!=": "ne",
                "<": "slt", ">": "sgt",
                "<=": "sle", ">=": "sge",
            }
            pred = pred_map.get(op.attrs.get("predicate", "=="), "eq")
            tmp_i1 = self._fresh_tmp()
            tmp_ext = self._fresh_tmp()
            l, r = resolve(op.operands[0]), resolve(op.operands[1])
            self._emit(f"  {tmp_i1} = icmp {pred} i32 {l}, {r}")
            self._emit(f"  {tmp_ext} = zext i1 {tmp_i1} to i32")
            if op.result:
                ssa[op.result] = tmp_ext

        elif op.name == "minilang.assign":
            name = op.attrs["name"]
            if name not in self._vars:
                alloca = f"%var.{name}"
                self._vars[name] = alloca
                self._emit(f"  {alloca} = alloca i32")
            self._emit(f"  store i32 {resolve(op.operands[0])}, i32* {self._vars[name]}")

        elif op.name == "minilang.var":
            name = op.attrs["name"]
            if name not in self._vars:
                alloca = f"%var.{name}"
                self._vars[name] = alloca
                self._emit(f"  {alloca} = alloca i32")
            tmp = self._fresh_tmp()
            self._emit(f"  {tmp} = load i32, i32* {self._vars[name]}")
            if op.result:
                ssa[op.result] = tmp

        elif op.name == "minilang.print":
            fmt_ptr = self._fresh_tmp()
            self._emit(f'  {fmt_ptr} = getelementptr [4 x i8], [4 x i8]* @.fmt, i32 0, i32 0')
            self._emit(f'  call i32 (i8*, ...) @printf(i8* {fmt_ptr}, i32 {resolve(op.operands[0])})')

        elif op.name == "minilang.if":
            cond_val = resolve(op.operands[0])
            cond_i1 = self._fresh_tmp()
            self._emit(f"  {cond_i1} = trunc i32 {cond_val} to i1")
            then_label = self._fresh_label("if_then")
            else_label = self._fresh_label("if_else") if len(op.regions) > 1 else None
            end_label  = self._fresh_label("if_end")
            br_false = else_label if else_label else end_label
            self._emit(f"  br i1 {cond_i1}, label %{then_label}, label %{br_false}")
            self._emit(f"{then_label}:")
            self._lower_region(op.regions[0])
            self._emit(f"  br label %{end_label}")
            if else_label:
                self._emit(f"{else_label}:")
                self._lower_region(op.regions[1])
                self._emit(f"  br label %{end_label}")
            self._emit(f"{end_label}:")

        elif op.name == "minilang.while":
            cond_label = self._fresh_label("while_cond")
            body_label = self._fresh_label("while_body")
            end_label  = self._fresh_label("while_end")
            self._emit(f"  br label %{cond_label}")
            self._emit(f"{cond_label}:")
            # Build cond region inline — last value in region is the condition
            cond_ssa: Dict[str, str] = {}
            for cop in op.regions[0].ops:
                self._lower_op(cop, cond_ssa)
            # The last produced value is the condition
            last_result = None
            for cop in op.regions[0].ops:
                if cop.result:
                    last_result = cond_ssa.get(cop.result, cop.result)
            if last_result:
                cond_i1 = self._fresh_tmp()
                self._emit(f"  {cond_i1} = trunc i32 {last_result} to i1")
                self._emit(f"  br i1 {cond_i1}, label %{body_label}, label %{end_label}")
            else:
                self._emit(f"  br label %{end_label}")
            self._emit(f"{body_label}:")
            self._lower_region(op.regions[1])
            self._emit(f"  br label %{cond_label}")
            self._emit(f"{end_label}:")

        else:
            self._emit(f"  ; unhandled op: {op.name}")
