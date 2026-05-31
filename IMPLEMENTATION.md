# MiniLang Compiler — Implementation Reference

## Lexer (`src/lexer/lexer.py`)

**Input:** Raw MiniLang source string  
**Output:** `List[Token]`

The lexer is a single-pass character scanner with no lookahead buffer.  It maintains a current position, line, and column counter.

### Token types

```python
class TokenType(Enum):
    INTEGER, IDENT                          # literals
    LET, PRINT, IF, ELSE, WHILE             # keywords
    PLUS, MINUS, STAR, SLASH, ASSIGN        # operators
    EQ, NEQ, LT, GT, LEQ, GEQ              # comparisons
    LPAREN, RPAREN, LBRACE, RBRACE          # delimiters
    SEMICOLON, EOF
```

### Key design points

- Comments (`//` to end of line) are consumed silently by `_skip_whitespace_and_comments()`.
- Two-character operators (`==`, `!=`, `<=`, `>=`) use one character of lookahead via `_peek(1)`.
- Unknown characters raise `LexerError` with line/column information.

---

## Parser (`src/parser/parser.py`)

**Input:** `List[Token]`  
**Output:** `Program` (AST root node)

Recursive-descent LL(1) parser.

### Grammar

```
program     ::= stmt* EOF
stmt        ::= let_decl | assign | print_stmt | if_stmt | while_stmt
let_decl    ::= 'let' IDENT '=' expr ';'
assign      ::= IDENT '=' expr ';'
print_stmt  ::= 'print' '(' expr ')' ';'
if_stmt     ::= 'if' '(' cmp_expr ')' '{' stmt* '}' ('else' '{' stmt* '}')?
while_stmt  ::= 'while' '(' cmp_expr ')' '{' stmt* '}'
cmp_expr    ::= expr (('=='|'!='|'<'|'>'|'<='|'>=') expr)?
expr        ::= term (('+'|'-') term)*
term        ::= factor (('*'|'/') factor)*
factor      ::= INT | IDENT | '-' factor | '(' expr ')'
```

### Operator precedence (low → high)

| Level | Operators | Rule |
|-------|-----------|------|
| 1 | `+` `-` | `expr` |
| 2 | `*` `/` | `term` |
| 3 | unary `-` | `factor` |
| 4 | `()` | `factor` |

Comparison operators are intentionally outside the arithmetic expression hierarchy to prevent chaining (`1 < 2 < 3` is not valid).

---

## AST (`src/ast/nodes.py`)

All AST nodes inherit from `ASTNode`.

| Node | Fields | Description |
|------|--------|-------------|
| `Program` | `body: List[ASTNode]` | Root node |
| `LetDecl` | `name: str`, `value: ASTNode` | Variable declaration |
| `Assign` | `name: str`, `value: ASTNode` | Re-assignment |
| `BinOp` | `op: str`, `left`, `right` | Binary arithmetic |
| `UnaryOp` | `op: str`, `operand` | Unary negation |
| `Comparison` | `op: str`, `left`, `right` | Relational comparison |
| `Var` | `name: str` | Variable reference |
| `IntLit` | `value: int` | Integer literal |
| `Print` | `expr: ASTNode` | Print statement |
| `IfStmt` | `cond`, `then_body`, `else_body` | Conditional |
| `WhileStmt` | `cond`, `body` | Loop |

Each node implements `_fmt(indent)` for pretty-printing and `accept(visitor)` for the visitor pattern used by the IR builder.

---

## Custom xDSL Dialect (`src/dialect/`)

### Dialect descriptor

```python
class MiniLangDialect:
    name = "minilang"
    ops = [
        "minilang.constant",
        "minilang.add",
        "minilang.sub",
        "minilang.mul",
        "minilang.div",
        "minilang.var",
        "minilang.assign",
        "minilang.print",
        "minilang.compare",
        "minilang.if",
        "minilang.while",
    ]
```

### Operation structure

```python
@dataclass
class MLOp:
    name: str                     # "minilang.add"
    result: Optional[str]         # SSA result name or None (side-effecting)
    operands: List[str]           # SSA input names
    attrs: Dict[str, Any]         # compile-time attributes
    regions: List[MiniLangIR]     # nested regions (for if/while)
```

### IR text format

```
%2 = minilang.add(%0, %1)
%3 = minilang.constant() {'value': 5}
minilang.assign(%3) {'name': 'x'}
minilang.print(%2)
minilang.if(%cond) {
  minilang.print(%val)
}
```

### Operation factories

```python
ConstantOp(value: int) → MLOp        # %n = minilang.constant() {value}
AddOp(lhs, rhs)        → MLOp        # %n = minilang.add(lhs, rhs)
SubOp(lhs, rhs)        → MLOp
MulOp(lhs, rhs)        → MLOp
DivOp(lhs, rhs)        → MLOp
CompareOp(op, lhs, rhs) → MLOp       # %n = minilang.compare(l, r) {predicate}
VarOp(name)            → MLOp        # %n = minilang.var() {name}
AssignOp(name, val)    → MLOp        # minilang.assign(val) {name}
PrintOp(val)           → MLOp        # minilang.print(val)
IfOp(cond, then, else) → MLOp        # minilang.if(cond) { ... } { ... }
WhileOp(cond_r, body_r) → MLOp       # minilang.while() { ... } { ... }
```

---

## IR Builder (`src/dialect/ir_builder.py`)

Implements the visitor pattern over AST nodes to produce MiniLang dialect IR.

### Variable handling

The IR builder maintains an environment `_env: Dict[str, str]` mapping variable names to their current SSA value.  On `LetDecl` or `Assign`, the new SSA value is recorded; on `Var`, the stored SSA name is returned.

### Region handling

Nested regions (for `if`/`while`) are built by temporarily swapping the active `_ir` accumulator:

```python
def _build_block(self, stmts) -> MiniLangIR:
    saved = self._ir          # save parent IR
    self._ir = MiniLangIR()   # fresh region IR
    for stmt in stmts:
        stmt.accept(self)
    result = self._ir
    self._ir = saved          # restore parent IR
    return result
```

---

## Optimization Passes (`src/passes/`)

### Constant Folding (`constant_folding.py`)

**Algorithm:** Single forward pass with a `constants: Dict[str, int]` tracking all SSA values that are compile-time known.

```
Before:
  %0 = minilang.constant() {value = 5}
  %1 = minilang.constant() {value = 7}
  %2 = minilang.add(%0, %1)
  minilang.print(%2)

After:
  %0 = minilang.constant() {value = 5}
  %1 = minilang.constant() {value = 7}
  %2 = minilang.constant() {value = 12}   ← folded
  minilang.print(%2)
```

The original SSA name (`%2`) is preserved on the new constant so downstream uses are unaffected without a renaming pass.

**Safety:** Division by zero is never folded.

### Dead Code Elimination (`dead_code_elimination.py`)

**Algorithm:** Collects the set of all SSA names used as operands (`used`), then drops any pure op whose result is not in `used`.

```
Before:
  %0 = minilang.constant() {value = 99}   ← result never used
  %1 = minilang.constant() {value = 5}
  minilang.print(%1)

After:
  %1 = minilang.constant() {value = 5}
  minilang.print(%1)
```

Side-effecting ops (`assign`, `print`, `if`, `while`) are never eliminated.

### Pass Manager (`pass_manager.py`)

```python
pm = PassManager()
pm.add_pass(ConstantFoldingPass())
pm.add_pass(DeadCodeEliminationPass())
optimized_ir = pm.run(ir)
```

---

## MLIR Lowering (`src/lowering/mlir_lowering.py`)

Produces a complete `module { func.func @main() { ... } }` MLIR text representation.

### Key mappings

```
minilang.constant {value=5}     →  %n = arith.constant 5 : i32
minilang.add(%a, %b)            →  %n = arith.addi %a, %b : i32
minilang.compare(%a, %b){eq}    →  %n = arith.cmpi eq, %a, %b : i32
minilang.assign(%v){name='x'}   →  %mem_x = memref.alloca() : memref<i32>
                                    memref.store %v, %mem_x[] : memref<i32>
minilang.print(%v)              →  func.call @printf(%v) : (i32) -> ()
minilang.if(%cond)              →  scf.if %cond { ... } else { ... }
```

---

## LLVM IR Generation (`src/lowering/llvm_lowering.py`)

Generates valid LLVM IR text using a single-pass strategy with a local SSA renaming map.

### Skeleton output

```llvm
; MiniLang Compiler — LLVM IR output
@.fmt = private unnamed_addr constant [4 x i8] c"%d\0A\00"
declare i32 @printf(i8* nocapture, ...)

define i32 @main() {
entry:
  %var.x = alloca i32
  %t0 = add i32 0, 5
  store i32 %t0, i32* %var.x
  %t1 = add i32 0, 10
  store i32 %t1, i32* %var.y
  ...
  %fmt0 = getelementptr [4 x i8], [4 x i8]* @.fmt, i32 0, i32 0
  call i32 (i8*, ...) @printf(i8* %fmt0, i32 %t3)
  ret i32 0
}
```

### If/while lowering

```
if (cond):
  %cond_i1 = trunc i32 %cond to i1
  br i1 %cond_i1, label %if_then0, label %if_else0
if_then0:
  ... then body ...
  br label %if_end0
if_else0:
  ... else body ...
  br label %if_end0
if_end0:
```

```
while:
  br label %while_cond0
while_cond0:
  ... condition ...
  %c = trunc i32 %last_cond to i1
  br i1 %c, label %while_body0, label %while_end0
while_body0:
  ... body ...
  br label %while_cond0
while_end0:
```

---

## Compiler Driver (`src/driver/compiler.py`)

Orchestrates all stages and returns a `CompilationResult` containing:

- `tokens` — token list
- `ast` — parsed Program node
- `ir` — pre-optimization dialect IR
- `optimized_ir` — post-optimization dialect IR
- `mlir_text` — MLIR lowering string
- `llvm_ir` — LLVM IR string
- `timings` — per-stage wall-clock times in ms
- `metrics` — op counts, fold counts, elimination counts
- `errors` — list of error messages (empty on success)

All pipeline errors are caught and stored in `errors`; the driver never throws.
