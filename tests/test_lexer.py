"""Unit tests for the MiniLang lexer."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from src.lexer import Lexer, TokenType
from src.lexer.lexer import LexerError


def tokens(src):
    return [(t.type, t.value) for t in Lexer(src).tokenize() if t.type != TokenType.EOF]


def test_integers():
    toks = tokens("42 100 0")
    assert toks == [
        (TokenType.INTEGER, "42"),
        (TokenType.INTEGER, "100"),
        (TokenType.INTEGER, "0"),
    ]


def test_keywords():
    toks = tokens("let print if else while")
    types = [t for t, _ in toks]
    assert types == [TokenType.LET, TokenType.PRINT, TokenType.IF,
                     TokenType.ELSE, TokenType.WHILE]


def test_operators():
    toks = tokens("+ - * / = == != < > <= >=")
    types = [t for t, _ in toks]
    assert types == [
        TokenType.PLUS, TokenType.MINUS, TokenType.STAR, TokenType.SLASH,
        TokenType.ASSIGN, TokenType.EQ, TokenType.NEQ,
        TokenType.LT, TokenType.GT, TokenType.LEQ, TokenType.GEQ,
    ]


def test_comment_skipped():
    toks = tokens("let x = 5; // this is a comment\nlet y = 10;")
    types = [t for t, _ in toks]
    assert TokenType.IDENT in types
    # Comments should not produce tokens
    for t, v in toks:
        assert "//" not in v


def test_unknown_char():
    with pytest.raises(LexerError):
        tokens("let x = @5;")


def test_full_program():
    src = "let x = 5; print(x);"
    toks = tokens(src)
    assert toks[0] == (TokenType.LET, "let")
    assert toks[1] == (TokenType.IDENT, "x")


def test_line_tracking():
    src = "let x = 1;\nlet y = 2;"
    all_toks = Lexer(src).tokenize()
    # 'let' on line 2 should have line=2
    let2 = [t for t in all_toks if t.type == TokenType.LET]
    assert len(let2) == 2
    assert let2[0].line == 1
    assert let2[1].line == 2
