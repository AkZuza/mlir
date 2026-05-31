"""MiniLang AST node definitions."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional


class ASTNode:
    """Base class for all AST nodes."""

    def accept(self, visitor: "ASTVisitor"):
        method = "visit_" + type(self).__name__
        return getattr(visitor, method, visitor.generic_visit)(self)

    def __repr__(self) -> str:
        return self._fmt(0)

    def _fmt(self, indent: int) -> str:
        return " " * indent + type(self).__name__


@dataclass
class Program(ASTNode):
    body: List[ASTNode] = field(default_factory=list)

    def _fmt(self, indent: int) -> str:
        lines = [" " * indent + "Program"]
        for stmt in self.body:
            lines.append(stmt._fmt(indent + 2))
        return "\n".join(lines)


@dataclass
class LetDecl(ASTNode):
    name: str
    value: ASTNode

    def _fmt(self, indent: int) -> str:
        return " " * indent + f"LetDecl({self.name})\n" + self.value._fmt(indent + 2)


@dataclass
class Assign(ASTNode):
    name: str
    value: ASTNode

    def _fmt(self, indent: int) -> str:
        return " " * indent + f"Assign({self.name})\n" + self.value._fmt(indent + 2)


@dataclass
class BinOp(ASTNode):
    op: str
    left: ASTNode
    right: ASTNode

    def _fmt(self, indent: int) -> str:
        pad = " " * indent
        return (
            f"{pad}BinOp({self.op})\n"
            + self.left._fmt(indent + 2) + "\n"
            + self.right._fmt(indent + 2)
        )


@dataclass
class UnaryOp(ASTNode):
    op: str
    operand: ASTNode

    def _fmt(self, indent: int) -> str:
        pad = " " * indent
        return f"{pad}UnaryOp({self.op})\n" + self.operand._fmt(indent + 2)


@dataclass
class Comparison(ASTNode):
    op: str
    left: ASTNode
    right: ASTNode

    def _fmt(self, indent: int) -> str:
        pad = " " * indent
        return (
            f"{pad}Comparison({self.op})\n"
            + self.left._fmt(indent + 2) + "\n"
            + self.right._fmt(indent + 2)
        )


@dataclass
class Var(ASTNode):
    name: str

    def _fmt(self, indent: int) -> str:
        return " " * indent + f"Var({self.name})"


@dataclass
class IntLit(ASTNode):
    value: int

    def _fmt(self, indent: int) -> str:
        return " " * indent + f"IntLit({self.value})"


@dataclass
class Print(ASTNode):
    expr: ASTNode

    def _fmt(self, indent: int) -> str:
        return " " * indent + "Print\n" + self.expr._fmt(indent + 2)


@dataclass
class IfStmt(ASTNode):
    cond: ASTNode
    then_body: List[ASTNode] = field(default_factory=list)
    else_body: List[ASTNode] = field(default_factory=list)

    def _fmt(self, indent: int) -> str:
        pad = " " * indent
        lines = [f"{pad}IfStmt", self.cond._fmt(indent + 2), f"{pad}  then:"]
        for s in self.then_body:
            lines.append(s._fmt(indent + 4))
        if self.else_body:
            lines.append(f"{pad}  else:")
            for s in self.else_body:
                lines.append(s._fmt(indent + 4))
        return "\n".join(lines)


@dataclass
class WhileStmt(ASTNode):
    cond: ASTNode
    body: List[ASTNode] = field(default_factory=list)

    def _fmt(self, indent: int) -> str:
        pad = " " * indent
        lines = [f"{pad}WhileStmt", self.cond._fmt(indent + 2), f"{pad}  body:"]
        for s in self.body:
            lines.append(s._fmt(indent + 4))
        return "\n".join(lines)


class ASTVisitor:
    def generic_visit(self, node: ASTNode):
        raise NotImplementedError(f"No visitor for {type(node).__name__}")
