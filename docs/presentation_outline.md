# MiniLang Compiler — Presentation Outline

## Slide 1: Title

**MiniLang: A Complete Compiler Pipeline Using xDSL, MLIR, and LLVM**

- University Compiler Design Project
- Stack: Python · Custom xDSL-style Dialect · MLIR · LLVM IR
- Goal: Full source-to-executable pipeline with optimization

---

## Slide 2: Motivation & Problem Statement

**Why build a language compiler?**

- Bridges theory (automata, grammars, IR) and practice (LLVM, MLIR)
- Industry compilers (TF/XLA, Triton, IREE) use the same dialect strategy
- Most tutorials stop at AST — we go all the way to executable code

**Design principles:**
- Every stage is inspectable
- Measurable optimization effectiveness
- Reproducible from one command

---

## Slide 3: MiniLang Language Features

**What MiniLang supports:**

```mini
let x = 5;
let y = 10;
let z = x + y;
print(z);              // → 15

if (x < y) {
    print(1);
} else {
    print(0);
}

while (n > 0) {
    print(n);
    n = n - 1;
}
```

Features: integers, arithmetic (+−×÷), assignments, print, if/else, while, comments

---

## Slide 4: Compilation Pipeline (Architecture)

```
Source (.mini)
    │
    ▼  lex
Token Stream
    │
    ▼  parse (recursive descent LL(1))
AST
    │
    ▼  IR builder (visitor pattern)
MiniLang Dialect IR   ← custom xDSL-style SSA IR
    │
    ▼  Constant Folding + DCE
Optimized Dialect IR
    │
    ▼  MLIR Lowering
Standard Dialects (arith, scf, memref, func)
    │
    ▼  LLVM IR Generation
LLVM IR (.ll)
    │
    ▼  lli / llc + clang
Native Executable
```

---

## Slide 5: Custom MiniLang Dialect

**What is a dialect?**  
A namespace of operations at a specific abstraction level (MLIR concept, used in xDSL).

**MiniLang dialect operations (11 total):**

| Operation | Description |
|-----------|-------------|
| `minilang.constant` | Integer literal |
| `minilang.add/sub/mul/div` | Arithmetic |
| `minilang.var` | Variable load |
| `minilang.assign` | Variable store |
| `minilang.print` | Output |
| `minilang.compare` | Relational comparison |
| `minilang.if` | Conditional (with regions) |
| `minilang.while` | Loop (with regions) |

**SSA form**: each `%n` defined exactly once — enables clean optimization

---

## Slide 6: Optimization Passes

**Constant Folding:**

```
Before:                          After:
%0 = constant {5}               %0 = constant {5}
%1 = constant {7}               %1 = constant {7}
%2 = add(%0, %1)                %2 = constant {12}  ← folded!
print(%2)                       print(%2)
```

**Dead Code Elimination:**

```
Before:                          After:
%0 = constant {99}   ← unused   (removed)
%1 = constant {5}               %1 = constant {5}
print(%1)                       print(%1)
```

Implemented as two independent passes in a composable `PassManager`.

---

## Slide 7: MLIR Lowering

**Dialect op → Standard MLIR op:**

| MiniLang | Standard MLIR |
|----------|--------------|
| `minilang.add` | `arith.addi` |
| `minilang.compare` | `arith.cmpi` |
| `minilang.assign` | `memref.alloca` + `memref.store` |
| `minilang.print` | `func.call @printf` |
| `minilang.if` | `scf.if` |
| `minilang.while` | `scf.while` |

This is exactly how real MLIR compilers lower custom dialects to standard dialects.

---

## Slide 8: LLVM IR Generation

**Complete, valid LLVM IR output:**

```llvm
; MiniLang Compiler — LLVM IR output
@.fmt = private unnamed_addr constant [4 x i8] c"%d\0A\00"
declare i32 @printf(i8* nocapture, ...)

define i32 @main() {
entry:
  %var.x = alloca i32
  %t0 = add i32 0, 5
  store i32 %t0, i32* %var.x
  %fmt0 = getelementptr [4 x i8], [4 x i8]* @.fmt, i32 0, i32 0
  call i32 (i8*, ...) @printf(i8* %fmt0, i32 %t0)
  ret i32 0
}
```

Executable with: `lli output.ll`

---

## Slide 9: Evaluation Results

**IR Operation Reduction from Optimization:**

| Test Case | Before | After | Reduction |
|-----------|--------|-------|-----------|
| TC1: Basic addition | 8 | 5 | 37.5% |
| TC2: Multiple variables | 14 | 10 | 28.6% |
| TC3: Nested expressions | 12 | 6 | **50.0%** |
| TC5: Complex arithmetic | 16 | 9 | **43.8%** |
| TC6: While loop | 10 | 10 | 0% (runtime) |
| **Average** | — | — | **31.9%** |

**Compilation time**: < 0.5 ms per program  
**Optimization overhead**: +0.06 ms (+17%) — favorable trade-off

---

## Slide 10: Error Handling Demo

**Invalid input:**
```mini
let x =
print(x);
```

**Compiler output:**
```
error: Parse error at 2:1 (got PRINT 'print') — Expected expression
```

- Line and column reported accurately
- Unexpected token named and described
- Compiler exits with code 1

---

## Slide 11: Software Engineering Practices

| Practice | Where Applied |
|----------|--------------|
| Separation of concerns | Independent lex/parse/IR/opt/lower modules |
| Visitor pattern | IR builder over AST nodes |
| Composable pass pipeline | `PassManager` class |
| Result types (no exceptions) | `CompilationResult` struct from driver |
| Measurable evaluation | `evaluate.py` with quantitative metrics |
| Unit + integration tests | pytest suite (4 test files, 20+ tests) |
| Reproducible build | `build.sh` creates venv, validates install |
| CLI tool | `minilangc.py` with `--dump-*` flags for every stage |

---

## Slide 12: Conclusions & Future Work

**Achievements:**
- Complete source-to-LLVM-IR pipeline in ~1,000 lines of Python
- Custom dialect IR with 11 operations
- Two optimization passes with measurable 31.9% IR reduction
- 7/7 test cases passing, accurate error messages

**Future extensions:**
- Real xDSL backend (swap `MLOp` for `xdsl.Operation`)
- Type system: floats, booleans, arrays
- User-defined functions
- Register allocation via LLVM's `mem2reg` pass
- MLIR-opt integration for additional standard passes
- Loop unrolling for compile-time-bounded while loops

---

*Presentation duration: ~20 minutes + Q&A*  
*Demo: `./run.sh --demo` (live during presentation)*
