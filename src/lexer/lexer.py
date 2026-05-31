"""MiniLang Lexer — converts source text into a token stream."""

from __future__ import annotations
from dataclasses import dataclass
from enum import Enum, auto
from typing import List


class TokenType(Enum):
    # Literals
    INTEGER   = auto()
    IDENT     = auto()

    # Keywords
    LET       = auto()
    PRINT     = auto()
    IF        = auto()
    ELSE      = auto()
    WHILE     = auto()

    # Operators
    PLUS      = auto()
    MINUS     = auto()
    STAR      = auto()
    SLASH     = auto()
    ASSIGN    = auto()  # =

    # Comparison
    EQ        = auto()  # ==
    NEQ       = auto()  # !=
    LT        = auto()  # <
    GT        = auto()  # >
    LEQ       = auto()  # <=
    GEQ       = auto()  # >=

    # Delimiters
    LPAREN    = auto()
    RPAREN    = auto()
    LBRACE    = auto()
    RBRACE    = auto()
    SEMICOLON = auto()

    # Special
    EOF       = auto()


KEYWORDS: dict[str, TokenType] = {
    "let":   TokenType.LET,
    "print": TokenType.PRINT,
    "if":    TokenType.IF,
    "else":  TokenType.ELSE,
    "while": TokenType.WHILE,
}


@dataclass
class Token:
    type: TokenType
    value: str
    line: int
    col: int

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.value!r}, {self.line}:{self.col})"


class LexerError(Exception):
    def __init__(self, msg: str, line: int, col: int):
        super().__init__(f"Lexer error at {line}:{col} — {msg}")
        self.line = line
        self.col = col


class Lexer:
    """Single-pass lexer for MiniLang source code."""

    def __init__(self, source: str):
        self._src = source
        self._pos = 0
        self._line = 1
        self._col = 1

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def tokenize(self) -> List[Token]:
        tokens: List[Token] = []
        while True:
            tok = self._next_token()
            tokens.append(tok)
            if tok.type is TokenType.EOF:
                break
        return tokens

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _peek(self, offset: int = 0) -> str:
        idx = self._pos + offset
        return self._src[idx] if idx < len(self._src) else ""

    def _advance(self) -> str:
        ch = self._src[self._pos]
        self._pos += 1
        if ch == "\n":
            self._line += 1
            self._col = 1
        else:
            self._col += 1
        return ch

    def _skip_whitespace_and_comments(self) -> None:
        while self._pos < len(self._src):
            ch = self._peek()
            if ch in " \t\r\n":
                self._advance()
            elif ch == "/" and self._peek(1) == "/":
                # Line comment — skip to end of line
                while self._pos < len(self._src) and self._peek() != "\n":
                    self._advance()
            else:
                break

    def _read_integer(self, start_line: int, start_col: int) -> Token:
        buf: List[str] = []
        while self._pos < len(self._src) and self._peek().isdigit():
            buf.append(self._advance())
        return Token(TokenType.INTEGER, "".join(buf), start_line, start_col)

    def _read_ident_or_keyword(self, start_line: int, start_col: int) -> Token:
        buf: List[str] = []
        while self._pos < len(self._src) and (self._peek().isalnum() or self._peek() == "_"):
            buf.append(self._advance())
        word = "".join(buf)
        tok_type = KEYWORDS.get(word, TokenType.IDENT)
        return Token(tok_type, word, start_line, start_col)

    def _next_token(self) -> Token:
        self._skip_whitespace_and_comments()

        if self._pos >= len(self._src):
            return Token(TokenType.EOF, "", self._line, self._col)

        line, col = self._line, self._col
        ch = self._peek()

        if ch.isdigit():
            return self._read_integer(line, col)

        if ch.isalpha() or ch == "_":
            return self._read_ident_or_keyword(line, col)

        self._advance()  # consume the character

        single: dict[str, TokenType] = {
            "+": TokenType.PLUS,
            "-": TokenType.MINUS,
            "*": TokenType.STAR,
            "/": TokenType.SLASH,
            "(": TokenType.LPAREN,
            ")": TokenType.RPAREN,
            "{": TokenType.LBRACE,
            "}": TokenType.RBRACE,
            ";": TokenType.SEMICOLON,
        }

        if ch in single:
            return Token(single[ch], ch, line, col)

        # Two-character operators
        nxt = self._peek()
        if ch == "=" and nxt == "=":
            self._advance()
            return Token(TokenType.EQ, "==", line, col)
        if ch == "!" and nxt == "=":
            self._advance()
            return Token(TokenType.NEQ, "!=", line, col)
        if ch == "<" and nxt == "=":
            self._advance()
            return Token(TokenType.LEQ, "<=", line, col)
        if ch == ">" and nxt == "=":
            self._advance()
            return Token(TokenType.GEQ, ">=", line, col)
        if ch == "<":
            return Token(TokenType.LT, "<", line, col)
        if ch == ">":
            return Token(TokenType.GT, ">", line, col)
        if ch == "=":
            return Token(TokenType.ASSIGN, "=", line, col)

        raise LexerError(f"Unexpected character {ch!r}", line, col)
