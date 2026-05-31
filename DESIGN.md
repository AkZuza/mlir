# MiniLang Compiler — Design Document

## Problem Statement

Modern compiler infrastructure (LLVM, MLIR, xDSL) is complex, and university courses struggle to demonstrate the full compilation pipeline without overwhelming students with boilerplate.  The goal of this project is to build a minimal but complete end-to-end compiler that:

1. Implements a real (if small) programming language.
2. Uses an industry-aligned intermediate representation strategy (dialect IR → standard dialects → LLVM IR).
3. Demonstrates meaningful optimization passes with measurable impact.
4. Is fully reproducible from a single `./build.sh` command.

---

## Design Goals

| Goal | Description |
|------|-------------|
| **Simplicity** | No features beyond what is needed to demonstrate the pipeline |
| **Extensibility** | Adding a new operation requires only a new `Op` factory + lowering case |
| **LLVM compatibility** | Final output is valid LLVM IR executable by `lli` |
| **Educational value** | Every stage is independently inspectable (`--dump-*` flags) |
| **Reproducibility** | One-command build and run, pure Python frontend |

---

## Alternatives Considered

### Option A: Direct LLVM IR Generation

**Approach:** Walk the AST and emit LLVM IR text directly (a traditional "naive" code generator).

**Pros:**
- Simplest implementation — fewest layers.
- No intermediate representation needed.
- Easy to map language constructs to LLVM instructions.

**Cons:**
- No reusable IR for applying machine-independent optimizations before LLVM.
- Optimization passes must be implemented at the LLVM IR level (complex).
- No clean separation between frontend semantics and backend concerns.
- Loses all the pedagogical value of understanding IR design.

---

### Option B: MLIR Only (No Custom Dialect)

**Approach:** Parse source → emit standard MLIR dialects (arith, scf) directly, then lower to LLVM dialect.

**Pros:**
- Uses real MLIR infrastructure.
- Can run through `mlir-opt` pipeline.

**Cons:**
- Requires MLIR to be installed (heavy dependency).
- Standard dialects don't model language-level constructs (variables, print) naturally.
- Optimization is delegated to MLIR's pass manager — students don't implement their own passes.
- The interesting pedagogical step (designing your own dialect) is skipped.

---

### Option C: xDSL + Custom Dialect + MLIR Lowering + LLVM (Chosen)

**Approach:** Design a custom dialect for MiniLang semantics, apply our own optimization passes, then lower through MLIR-style standard dialects to LLVM IR.

**Pros:**
- Students design and implement their own IR operations — deepest learning.
- Optimization passes operate at the dialect level where semantics are clear.
- Clean, inspectable intermediate stages at each level.
- Mirrors exactly how production compilers (like TensorFlow/XLA, Triton, IREE) work.
- Pure-Python implementation means zero MLIR/LLVM install required for the frontend.
- The architecture directly translates to real xDSL if MLIR integration is desired.

**Cons:**
- More layers to implement.
- Custom IR is not directly consumable by existing MLIR tools (without xDSL integration).

**Why this approach was chosen:**  
The three-tier IR strategy (custom dialect → standard dialects → LLVM IR) is precisely the strategy used in industry compilers built on MLIR. Understanding *why* each tier exists — and being able to implement one from scratch — is far more valuable than simply calling existing APIs. The pure-Python implementation makes the project accessible without complex tool chains while preserving all architectural lessons.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                    MiniLang Source (.mini file)                     │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  text
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│   LEXER  (src/lexer/lexer.py)                                       │
│   • Single-pass character scanner                                   │
│   • Produces: List[Token]                                           │
│   • Handles: keywords, identifiers, integers, operators, comments   │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  Token stream
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│   PARSER  (src/parser/parser.py)                                    │
│   • Recursive-descent, LL(1)                                        │
│   • Produces: Program (AST root)                                    │
│   • Handles: statements, expressions, precedence                    │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  AST
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│   IR BUILDER  (src/dialect/ir_builder.py)                           │
│   • Visitor pattern over AST nodes                                  │
│   • Produces: MiniLangIR (SSA-form custom dialect IR)               │
│   • Operations: constant, add, sub, mul, div, var, assign, print,  │
│                 compare, if, while                                   │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  MiniLang dialect IR
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│   OPTIMIZER  (src/passes/)                                          │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │  Constant Folding Pass                                        │  │
│   │  • Replaces arith ops with constant operands by a constant   │  │
│   │  • Single forward pass through the IR                        │  │
│   └──────────────────────────────────────────────────────────────┘  │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │  Dead Code Elimination Pass                                   │  │
│   │  • Removes unreferenced pure operations                       │  │
│   │  • Liveness analysis via use-set collection                   │  │
│   └──────────────────────────────────────────────────────────────┘  │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  Optimized MiniLang IR
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│   MLIR LOWERING  (src/lowering/mlir_lowering.py)                   │
│   • Maps each MiniLang op to standard MLIR dialect ops             │
│   • minilang.add     → arith.addi                                  │
│   • minilang.compare → arith.cmpi                                  │
│   • minilang.if      → scf.if                                      │
│   • minilang.print   → func.call @printf                           │
│   • minilang.assign  → memref.store                                │
│   • Produces: MLIR text (standard dialects)                        │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  Standard-dialect MLIR
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│   LLVM IR GENERATION  (src/lowering/llvm_lowering.py)              │
│   • Generates complete, valid LLVM IR text                         │
│   • Stack-allocates variables (alloca/store/load)                  │
│   • if/while → basic blocks + conditional branches                 │
│   • print → call to @printf with %d\n format                       │
│   • Produces: LLVM IR (.ll file compatible)                        │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  LLVM IR text
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│   EXECUTION  (lli / llc + clang)                                   │
│   • lli: JIT-interprets the LLVM IR                                │
│   • llc: compiles IR to native assembly                            │
│   • clang: links to native executable                              │
└─────────────────────────────────────────────────────────────────────┘
```

---

## xDSL Dialect Design

The MiniLang dialect follows xDSL conventions:

| Concept | xDSL/MLIR | MiniLang Implementation |
|---------|-----------|------------------------|
| Operation | `Operation` with `results`, `operands`, `attributes`, `regions` | `MLOp` dataclass |
| SSA Value | Typed `Value` | String SSA name (`%0`, `%1`, …) |
| Attribute | `IntegerAttr`, `StringAttr` | Python dict `attrs` |
| Region | `Region` containing a `Block` | `MiniLangIR` container |
| Dialect | `Dialect` with `ops` list | `MiniLangDialect` descriptor class |

The SSA numbering is global and monotonically increasing, reset per compilation unit.

---

## IR Lowering Strategy

### Dialect → MLIR mapping

| MiniLang Op | MLIR standard op | Notes |
|-------------|-----------------|-------|
| `minilang.constant` | `arith.constant` | Integer constant |
| `minilang.add` | `arith.addi` | Signed integer add |
| `minilang.sub` | `arith.subi` | |
| `minilang.mul` | `arith.muli` | |
| `minilang.div` | `arith.divsi` | Signed division |
| `minilang.compare` | `arith.cmpi` | Predicate mapped from `==`, `<`, etc. |
| `minilang.assign` | `memref.alloca` + `memref.store` | Stack variable |
| `minilang.var` | `memref.load` | Load from stack |
| `minilang.print` | `func.call @printf` | External libc printf |
| `minilang.if` | `scf.if` | Structured control flow |
| `minilang.while` | `scf.while` | |

### MLIR → LLVM IR mapping

| MLIR op | LLVM IR |
|---------|---------|
| `arith.addi` | `add i32` |
| `arith.cmpi eq` | `icmp eq i32` + `zext i1 to i32` |
| `memref.alloca` | `alloca i32` |
| `scf.if` | `br i1`, basic block split |
| `scf.while` | Three basic blocks: cond, body, end |
