"""Walks the AST and emits MiniLang dialect IR."""

from __future__ import annotations
from typing import Dict, Optional
from src.ast.nodes import (
    ASTNode, Program, LetDecl, Assign, BinOp, UnaryOp,
    Var, IntLit, Print, IfStmt, WhileStmt, Comparison, ASTVisitor
)
from src.dialect.minilang_dialect import (
    MiniLangIR, MLOp,
    ConstantOp, AddOp, SubOp, MulOp, DivOp,
    VarOp, AssignOp, PrintOp, IfOp, WhileOp, CompareOp,
    reset_ssa,
)


class IRBuilder(ASTVisitor):
    """Translates AST → MiniLang dialect IR (SSA form)."""

    def __init__(self):
        self._env: Dict[str, str] = {}   # variable name → SSA value holding its current value
        self._ir: MiniLangIR = MiniLangIR()

    def build(self, program: Program) -> MiniLangIR:
        reset_ssa()
        self._env.clear()
        self._ir = MiniLangIR()
        self.visit_Program(program)
        return self._ir

    def _emit(self, op: MLOp) -> MLOp:
        self._ir.append(op)
        return op

    def _eval_expr(self, node: ASTNode) -> str:
        """Evaluate expression node, return SSA name of result."""
        return node.accept(self)

    # ------------------------------------------------------------------
    # Statement visitors
    # ------------------------------------------------------------------

    def visit_Program(self, node: Program):
        for stmt in node.body:
            stmt.accept(self)

    def visit_LetDecl(self, node: LetDecl):
        val_ssa = self._eval_expr(node.value)
        self._env[node.name] = val_ssa
        # Emit an assign to track the name→value binding in the IR
        self._emit(AssignOp(node.name, val_ssa))

    def visit_Assign(self, node: Assign):
        val_ssa = self._eval_expr(node.value)
        self._env[node.name] = val_ssa
        self._emit(AssignOp(node.name, val_ssa))

    def visit_Print(self, node: Print):
        val_ssa = self._eval_expr(node.expr)
        self._emit(PrintOp(val_ssa))

    def visit_IfStmt(self, node: IfStmt):
        cond_ssa = self._eval_expr(node.cond)
        then_ir = self._build_block(node.then_body)
        else_ir = self._build_block(node.else_body) if node.else_body else None
        self._emit(IfOp(cond_ssa, then_ir, else_ir))

    def visit_WhileStmt(self, node: WhileStmt):
        # Condition and body regions must always load variables from memory
        # (not use cached SSA values) because the loop body mutates them.
        cond_ir = MiniLangIR()
        saved_ir = self._ir
        saved_env = self._env
        self._ir = cond_ir
        self._env = {}           # force VarOp (load) emission for all variables
        cond_ssa = self._eval_expr(node.cond)
        self._ir = saved_ir
        self._env = saved_env
        body_ir = self._build_while_body(node.body)
        self._emit(WhileOp(cond_ir, body_ir))

    # ------------------------------------------------------------------
    # Expression visitors
    # ------------------------------------------------------------------

    def visit_IntLit(self, node: IntLit) -> str:
        op = self._emit(ConstantOp(node.value))
        return op.result

    def visit_Var(self, node: Var) -> str:
        if node.name not in self._env:
            op = self._emit(VarOp(node.name))
            self._env[node.name] = op.result
        return self._env[node.name]

    def visit_BinOp(self, node: BinOp) -> str:
        l = self._eval_expr(node.left)
        r = self._eval_expr(node.right)
        op_map = {"+": AddOp, "-": SubOp, "*": MulOp, "/": DivOp}
        if node.op not in op_map:
            raise ValueError(f"Unknown binary operator: {node.op}")
        op = self._emit(op_map[node.op](l, r))
        return op.result

    def visit_UnaryOp(self, node: UnaryOp) -> str:
        if node.op == "-":
            zero = self._emit(ConstantOp(0))
            operand = self._eval_expr(node.operand)
            op = self._emit(SubOp(zero.result, operand))
            return op.result
        raise ValueError(f"Unknown unary operator: {node.op}")

    def visit_Comparison(self, node: Comparison) -> str:
        l = self._eval_expr(node.left)
        r = self._eval_expr(node.right)
        op = self._emit(CompareOp(node.op, l, r))
        return op.result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _build_block(self, stmts) -> MiniLangIR:
        saved = self._ir
        saved_env = dict(self._env)
        self._ir = MiniLangIR()
        for stmt in stmts:
            stmt.accept(self)
        result = self._ir
        self._ir = saved
        self._env = saved_env
        return result

    def _build_while_body(self, stmts) -> MiniLangIR:
        # While body must load variables fresh each iteration — clear env so
        # visit_Var emits VarOp (load from memory) instead of returning a
        # cached SSA constant from the declaration site.
        saved = self._ir
        saved_env = self._env
        self._ir = MiniLangIR()
        self._env = {}
        for stmt in stmts:
            stmt.accept(self)
        result = self._ir
        self._ir = saved
        self._env = saved_env
        return result
