"""Tests for optimization passes."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from src.lexer import Lexer
from src.parser import Parser
from src.dialect.ir_builder import IRBuilder
from src.passes import ConstantFoldingPass, DeadCodeEliminationPass, PassManager
from src.dialect.minilang_dialect import reset_ssa


def build_ir(src):
    reset_ssa()
    tokens = Lexer(src).tokenize()
    ast = Parser(tokens).parse()
    return IRBuilder().build(ast)


def test_constant_folding_add():
    ir = build_ir("let x = 3 + 4;")
    cf = ConstantFoldingPass()
    opt_ir = cf.run(ir)
    assert cf.folded_count >= 1
    # After folding, no minilang.add should remain
    for op in opt_ir.ops:
        assert op.name != "minilang.add"


def test_constant_folding_nested():
    ir = build_ir("let x = 2 * 3 + 4;")
    cf = ConstantFoldingPass()
    opt_ir = cf.run(ir)
    assert cf.folded_count >= 2  # 2*3=6, 6+4=10


def test_dce_removes_unused_constant():
    ir = build_ir("let x = 5; print(x);")
    # Manually add a dead constant to test DCE
    from src.dialect.minilang_dialect import ConstantOp
    dead_op = ConstantOp(999)
    ir.ops.insert(0, dead_op)
    dce = DeadCodeEliminationPass()
    opt_ir = dce.run(ir)
    # The dead constant (999) should be gone
    constants = [op for op in opt_ir.ops if op.name == "minilang.constant"]
    values = [op.attrs["value"] for op in constants]
    assert 999 not in values
    assert dce.eliminated_count >= 1


def test_pass_manager_pipeline():
    ir = build_ir("let z = 10 + 20;")
    pm = PassManager()
    pm.add_pass(ConstantFoldingPass()).add_pass(DeadCodeEliminationPass())
    opt_ir = pm.run(ir)
    assert opt_ir.op_count() <= ir.op_count()


def test_no_fold_division_by_zero():
    ir = build_ir("let x = 10 / 2;")
    # Inject a divide-by-zero scenario manually
    from src.dialect.minilang_dialect import ConstantOp, DivOp, MiniLangIR
    reset_ssa()
    zero_op = ConstantOp(0)
    five_op = ConstantOp(5)
    div_op = DivOp(five_op.result, zero_op.result)
    test_ir = MiniLangIR(ops=[five_op, zero_op, div_op])
    cf = ConstantFoldingPass()
    opt_ir = cf.run(test_ir)
    # Division by zero should NOT be folded
    assert any(op.name == "minilang.div" for op in opt_ir.ops)
