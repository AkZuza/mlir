"""MiniLang recursive-descent parser.

Grammar (informal):
  program     ::= stmt* EOF
  stmt        ::= let_decl | assign | print_stmt | if_stmt | while_stmt
  let_decl    ::= 'let' IDENT '=' expr ';'
  assign      ::= IDENT '=' expr ';'
  print_stmt  ::= 'print' '(' expr ')' ';'
  if_stmt     ::= 'if' '(' cmp_expr ')' '{' stmt* '}' ( 'else' '{' stmt* '}' )?
  while_stmt  ::= 'while' '(' cmp_expr ')' '{' stmt* '}'
  cmp_expr    ::= expr ( ('=='|'!='|'<'|'>'|'<='|'>=') expr )?
  expr        ::= term ( ('+'|'-') term )*
  term        ::= factor ( ('*'|'/') factor )*
  factor      ::= INT | IDENT | '-' factor | '(' expr ')'
"""

from __future__ import annotations
from typing import List
from src.lexer import Token, TokenType
from src.ast.nodes import (
    Program, LetDecl, Assign, BinOp, UnaryOp,
    Var, IntLit, Print, IfStmt, WhileStmt, Comparison, ASTNode
)

CMP_OPS = {
    TokenType.EQ, TokenType.NEQ,
    TokenType.LT, TokenType.GT,
    TokenType.LEQ, TokenType.GEQ,
}


class ParseError(Exception):
    def __init__(self, msg: str, token: Token):
        super().__init__(
            f"Parse error at {token.line}:{token.col} (got {token.type.name} {token.value!r}) — {msg}"
        )
        self.token = token


class Parser:
    def __init__(self, tokens: List[Token]):
        self._tokens = tokens
        self._pos = 0

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _peek(self) -> Token:
        return self._tokens[self._pos]

    def _advance(self) -> Token:
        tok = self._tokens[self._pos]
        if tok.type is not TokenType.EOF:
            self._pos += 1
        return tok

    def _expect(self, ttype: TokenType) -> Token:
        tok = self._peek()
        if tok.type is not ttype:
            raise ParseError(f"Expected {ttype.name}", tok)
        return self._advance()

    def _match(self, *types: TokenType) -> bool:
        return self._peek().type in types

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def parse(self) -> Program:
        stmts = []
        while not self._match(TokenType.EOF):
            stmts.append(self._parse_stmt())
        return Program(body=stmts)

    # ------------------------------------------------------------------
    # Statement rules
    # ------------------------------------------------------------------

    def _parse_stmt(self) -> ASTNode:
        tok = self._peek()
        if tok.type is TokenType.LET:
            return self._parse_let()
        if tok.type is TokenType.PRINT:
            return self._parse_print()
        if tok.type is TokenType.IF:
            return self._parse_if()
        if tok.type is TokenType.WHILE:
            return self._parse_while()
        if tok.type is TokenType.IDENT:
            # Could be assignment
            return self._parse_assign()
        raise ParseError("Unexpected token at statement start", tok)

    def _parse_let(self) -> LetDecl:
        self._expect(TokenType.LET)
        name_tok = self._expect(TokenType.IDENT)
        self._expect(TokenType.ASSIGN)
        val = self._parse_expr()
        self._expect(TokenType.SEMICOLON)
        return LetDecl(name=name_tok.value, value=val)

    def _parse_assign(self) -> Assign:
        name_tok = self._expect(TokenType.IDENT)
        self._expect(TokenType.ASSIGN)
        val = self._parse_expr()
        self._expect(TokenType.SEMICOLON)
        return Assign(name=name_tok.value, value=val)

    def _parse_print(self) -> Print:
        self._expect(TokenType.PRINT)
        self._expect(TokenType.LPAREN)
        expr = self._parse_expr()
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.SEMICOLON)
        return Print(expr=expr)

    def _parse_if(self) -> IfStmt:
        self._expect(TokenType.IF)
        self._expect(TokenType.LPAREN)
        cond = self._parse_cmp_expr()
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.LBRACE)
        then_body = self._parse_block()
        else_body: List[ASTNode] = []
        if self._match(TokenType.ELSE):
            self._advance()
            self._expect(TokenType.LBRACE)
            else_body = self._parse_block()
        return IfStmt(cond=cond, then_body=then_body, else_body=else_body)

    def _parse_while(self) -> WhileStmt:
        self._expect(TokenType.WHILE)
        self._expect(TokenType.LPAREN)
        cond = self._parse_cmp_expr()
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.LBRACE)
        body = self._parse_block()
        return WhileStmt(cond=cond, body=body)

    def _parse_block(self) -> List[ASTNode]:
        stmts = []
        while not self._match(TokenType.RBRACE, TokenType.EOF):
            stmts.append(self._parse_stmt())
        self._expect(TokenType.RBRACE)
        return stmts

    # ------------------------------------------------------------------
    # Expression rules
    # ------------------------------------------------------------------

    def _parse_cmp_expr(self) -> ASTNode:
        left = self._parse_expr()
        if self._peek().type in CMP_OPS:
            op_tok = self._advance()
            right = self._parse_expr()
            return Comparison(op=op_tok.value, left=left, right=right)
        return left

    def _parse_expr(self) -> ASTNode:
        node = self._parse_term()
        while self._match(TokenType.PLUS, TokenType.MINUS):
            op = self._advance().value
            right = self._parse_term()
            node = BinOp(op=op, left=node, right=right)
        return node

    def _parse_term(self) -> ASTNode:
        node = self._parse_factor()
        while self._match(TokenType.STAR, TokenType.SLASH):
            op = self._advance().value
            right = self._parse_factor()
            node = BinOp(op=op, left=node, right=right)
        return node

    def _parse_factor(self) -> ASTNode:
        tok = self._peek()

        if tok.type is TokenType.INTEGER:
            self._advance()
            return IntLit(value=int(tok.value))

        if tok.type is TokenType.IDENT:
            self._advance()
            return Var(name=tok.value)

        if tok.type is TokenType.MINUS:
            self._advance()
            return UnaryOp(op="-", operand=self._parse_factor())

        if tok.type is TokenType.LPAREN:
            self._advance()
            expr = self._parse_expr()
            self._expect(TokenType.RPAREN)
            return expr

        raise ParseError("Expected expression", tok)
