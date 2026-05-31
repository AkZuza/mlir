"""End-to-end compiler tests — verify LLVM IR is generated correctly."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from src.driver.compiler import Compiler


def compile_source(src, optimize=True):
    return Compiler(optimize=optimize).compile(src)


def test_simple_program():
    result = compile_source("let x = 5; print(x);")
    assert not result.errors
    assert result.llvm_ir
    assert "define i32 @main" in result.llvm_ir
    assert "@printf" in result.llvm_ir


def test_arithmetic():
    result = compile_source("let x = 2 + 3; print(x);")
    assert not result.errors
    assert result.llvm_ir


def test_constant_folded_in_llvm():
    result = compile_source("let x = 5 + 7; print(x);")
    assert not result.errors
    # With constant folding, the IR should contain 12 directly
    assert "12" in result.llvm_ir


def test_if_statement_generates_branches():
    src = "let x = 5; if (x > 3) { print(1); }"
    result = compile_source(src)
    assert not result.errors
    assert "br i1" in result.llvm_ir


def test_while_loop():
    src = "let n = 3; while (n > 0) { print(n); n = n - 1; }"
    result = compile_source(src)
    assert not result.errors
    # While loops generate a condition label
    assert "while_cond" in result.llvm_ir


def test_lexer_error_propagates():
    result = compile_source("let x = @5;")
    assert result.errors
    assert "Lexer error" in result.errors[0]


def test_parser_error_propagates():
    result = compile_source("let x =\nprint(x);")
    assert result.errors
    assert "error" in result.errors[0].lower()


def test_metrics_with_optimization():
    result = compile_source("let x = 3 + 4; let y = 5 * 2;")
    assert result.metrics["folded_ops"] > 0
    assert result.metrics["ir_ops_after"] <= result.metrics["ir_ops_before"]


def test_metrics_without_optimization():
    result = compile_source("let x = 3 + 4;", optimize=False)
    assert result.metrics["folded_ops"] == 0


def test_mlir_output():
    result = compile_source("let x = 10; print(x);")
    assert "func.func @main" in result.mlir_text
    assert "arith.constant" in result.mlir_text
