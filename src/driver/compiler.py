"""High-level compiler driver — orchestrates all pipeline stages."""

from __future__ import annotations
import time
from dataclasses import dataclass, field
from typing import Optional

from src.lexer import Lexer, Token
from src.parser import Parser
from src.ast.nodes import Program
from src.dialect import MiniLangIR
from src.dialect.ir_builder import IRBuilder
from src.passes import ConstantFoldingPass, DeadCodeEliminationPass, PassManager
from src.lowering import MLIRLowering, LLVMLowering


@dataclass
class CompilationResult:
    tokens: list = field(default_factory=list)
    ast: Optional[Program] = None
    ir: Optional[MiniLangIR] = None
    optimized_ir: Optional[MiniLangIR] = None
    mlir_text: str = ""
    llvm_ir: str = ""
    timings: dict = field(default_factory=dict)
    metrics: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)


class Compiler:
    def __init__(self, optimize: bool = True, verbose: bool = False):
        self.optimize = optimize
        self.verbose = verbose

    def compile(self, source: str) -> CompilationResult:
        result = CompilationResult()

        # ── Frontend ──────────────────────────────────────────────────
        t0 = time.perf_counter()
        try:
            lexer = Lexer(source)
            result.tokens = lexer.tokenize()
        except Exception as e:
            result.errors.append(f"Lexer error: {e}")
            return result

        try:
            parser = Parser(result.tokens)
            result.ast = parser.parse()
        except Exception as e:
            result.errors.append(f"Parse error: {e}")
            return result
        result.timings["frontend_ms"] = (time.perf_counter() - t0) * 1000

        # ── IR Generation ─────────────────────────────────────────────
        t1 = time.perf_counter()
        builder = IRBuilder()
        result.ir = builder.build(result.ast)
        result.metrics["ir_ops_before"] = result.ir.op_count()
        result.timings["ir_gen_ms"] = (time.perf_counter() - t1) * 1000

        # ── Optimization ──────────────────────────────────────────────
        t2 = time.perf_counter()
        if self.optimize:
            pm = PassManager()
            cf = ConstantFoldingPass()
            dce = DeadCodeEliminationPass()
            pm.add_pass(cf).add_pass(dce)
            result.optimized_ir = pm.run(result.ir)
            result.metrics["folded_ops"] = cf.folded_count
            result.metrics["eliminated_ops"] = dce.eliminated_count
        else:
            result.optimized_ir = result.ir
            result.metrics["folded_ops"] = 0
            result.metrics["eliminated_ops"] = 0
        result.metrics["ir_ops_after"] = result.optimized_ir.op_count()
        result.timings["opt_ms"] = (time.perf_counter() - t2) * 1000

        # ── MLIR Lowering ─────────────────────────────────────────────
        t3 = time.perf_counter()
        mlir = MLIRLowering()
        result.mlir_text = mlir.lower(result.optimized_ir)
        result.timings["mlir_lower_ms"] = (time.perf_counter() - t3) * 1000

        # ── LLVM IR Generation ────────────────────────────────────────
        t4 = time.perf_counter()
        llvm = LLVMLowering()
        result.llvm_ir = llvm.lower(result.optimized_ir)
        result.timings["llvm_lower_ms"] = (time.perf_counter() - t4) * 1000

        result.timings["total_ms"] = (time.perf_counter() - t0) * 1000
        return result
