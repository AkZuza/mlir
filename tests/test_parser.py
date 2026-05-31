"""Unit tests for the MiniLang parser."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from src.lexer import Lexer
from src.parser import Parser, ParseError
from src.ast.nodes import Program, LetDecl, IntLit, BinOp, Var, Print, IfStmt, WhileStmt


def parse(src):
    tokens = Lexer(src).tokenize()
    return Parser(tokens).parse()


def test_let_declaration():
    prog = parse("let x = 42;")
    assert len(prog.body) == 1
    stmt = prog.body[0]
    assert isinstance(stmt, LetDecl)
    assert stmt.name == "x"
    assert isinstance(stmt.value, IntLit)
    assert stmt.value.value == 42


def test_binop_precedence():
    prog = parse("let x = 2 + 3 * 4;")
    expr = prog.body[0].value
    # Should parse as 2 + (3 * 4), i.e. BinOp(+, IntLit(2), BinOp(*, ...))
    assert isinstance(expr, BinOp)
    assert expr.op == "+"
    assert isinstance(expr.right, BinOp)
    assert expr.right.op == "*"


def test_print_statement():
    prog = parse("print(42);")
    assert isinstance(prog.body[0], Print)


def test_if_statement():
    prog = parse("if (x > 0) { print(x); }")
    stmt = prog.body[0]
    assert isinstance(stmt, IfStmt)
    assert len(stmt.then_body) == 1
    assert len(stmt.else_body) == 0


def test_if_else():
    prog = parse("if (x == 1) { print(1); } else { print(0); }")
    stmt = prog.body[0]
    assert isinstance(stmt, IfStmt)
    assert len(stmt.then_body) == 1
    assert len(stmt.else_body) == 1


def test_while_statement():
    prog = parse("while (n > 0) { n = n - 1; }")
    stmt = prog.body[0]
    assert isinstance(stmt, WhileStmt)


def test_syntax_error_missing_semicolon():
    with pytest.raises(ParseError):
        parse("let x = 5")


def test_syntax_error_incomplete_assign():
    with pytest.raises(Exception):
        parse("let x =\nprint(x);")


def test_nested_expression():
    prog = parse("let z = (2 + 3) * 4;")
    expr = prog.body[0].value
    assert isinstance(expr, BinOp)
    assert expr.op == "*"
