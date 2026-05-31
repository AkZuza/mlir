# MiniLang Compiler

A complete, university-level compiler project demonstrating the full pipeline from source code to native executable using Python, xDSL-style dialect IR, MLIR, and LLVM.

---

## Project Overview

MiniLang is a small statically-typed imperative language. This compiler translates MiniLang source code through a sequence of well-defined intermediate representations:

```
Source Code
    │
    ▼
  Lexer  ─────────── Token stream
    │
    ▼
 Parser  ─────────── Abstract Syntax Tree (AST)
    │
    ▼
IR Builder ────────── MiniLang Dialect IR  (custom xDSL-style)
    │
    ▼
 Optimizer ─────────── Constant Folding + Dead Code Elimination
    │
    ▼
MLIR Lowering ──────── Standard Dialects (arith, scf, memref, func)
    │
    ▼
LLVM Lowering ──────── LLVM IR text
    │
    ▼
  lli/llc  ─────────── Native Executable
```

---

## Features

### Language Features
| Feature | Example |
|---------|---------|
| Integer variables | `let x = 42;` |
| Arithmetic | `let z = x + y * 2;` |
| Assignment | `x = x + 1;` |
| Print | `print(z);` |
| If / else | `if (x > 0) { ... } else { ... }` |
| While loop | `while (n > 0) { n = n - 1; }` |
| Comparison ops | `==  !=  <  >  <=  >=` |
| Line comments | `// this is a comment` |

### Compiler Features
- **Custom dialect IR** — SSA-based IR with 11 operation types
- **Constant folding** — folds compile-time arithmetic at IR level
- **Dead code elimination** — removes unused SSA values
- **MLIR text output** — standard dialect lowering (arith, scf, memref)
- **LLVM IR generation** — directly executable via `lli`
- **Measurable metrics** — op counts, timing per stage, fold counts

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.9+ |
| Dialect IR | Custom xDSL-style SSA IR (mirrors xDSL/MLIR structure) |
| Standard dialects | MLIR: arith, scf, memref, func |
| Code generation | LLVM IR (textual) |
| Execution | `lli` (LLVM JIT interpreter) |
| Testing | pytest |

> **xDSL note**: The dialect IR implemented here follows the same design
> principles as [xDSL](https://github.com/xdslproject/xdsl) — SSA values,
> operations with operands/attributes/regions, and dialect namespacing — but
> is implemented as a pure-Python in-process IR so the project runs without
> installing MLIR or xDSL. The `src/dialect/` module is designed to be
> swapped for real xDSL Operations with minimal changes.

---

## Repository Structure

```
project/
├── README.md              ← this file
├── DESIGN.md              ← design decisions & architecture
├── IMPLEMENTATION.md      ← per-component implementation notes
├── EVALUATION.md          ← benchmark results & metrics
├── build.sh               ← build & environment validation
├── run.sh                 ← compile and display pipeline stages
├── evaluate.py            ← automated evaluation & metrics collector
├── minilangc.py           ← compiler CLI entry point
├── requirements.txt
├── src/
│   ├── lexer/             ← tokenizer
│   ├── parser/            ← recursive-descent parser
│   ├── ast/               ← AST node definitions
│   ├── dialect/           ← MiniLang dialect IR + IR builder
│   ├── passes/            ← constant folding, DCE, pass manager
│   ├── lowering/          ← MLIR text lowering + LLVM IR generation
│   └── driver/            ← high-level Compiler class
├── testcases/             ← 6 valid + 1 invalid test programs
├── tests/                 ← pytest unit + integration tests
├── demo/                  ← demo scripts and screenshots
└── docs/                  ← architecture diagrams, presentation outline
```

---

## Build Instructions

```bash
git clone <repo-url>
cd project
./build.sh
```

The build script will:
1. Check Python ≥ 3.9
2. Create a `.venv` virtual environment
3. Install dependencies from `requirements.txt`
4. Check for optional LLVM tools (`lli`, `llc`, `clang`)
5. Validate all module imports
6. Run a smoke test

---

## Run Instructions

Activate the virtual environment first:

```bash
source .venv/bin/activate
```

### Compile a single file (all stages)

```bash
./run.sh testcases/testcase1.mini
```

### Run the built-in demo

```bash
./run.sh --demo
```

### Using the CLI directly

```bash
# Show token stream
python minilangc.py testcases/testcase1.mini --dump-tokens

# Show AST
python minilangc.py testcases/testcase1.mini --dump-ast

# Show MiniLang dialect IR (before optimization)
python minilangc.py testcases/testcase1.mini --dump-ir

# Show optimized IR
python minilangc.py testcases/testcase1.mini --dump-opt-ir

# Show MLIR lowering
python minilangc.py testcases/testcase1.mini --dump-mlir

# Show LLVM IR
python minilangc.py testcases/testcase1.mini --dump-llvm

# Show all + timing stats
python minilangc.py testcases/testcase1.mini --dump-llvm --stats

# Disable optimization
python minilangc.py testcases/testcase1.mini --dump-ir --no-opt

# Execute via lli (requires LLVM tools)
python minilangc.py testcases/testcase1.mini --run

# Write LLVM IR to file
python minilangc.py testcases/testcase1.mini --emit-llvm output.ll
```

---

## Example Output

Input: `testcases/testcase1.mini`

```mini
let x = 5;
let y = 10;
let z = x + y;
print(z);
```

**Token Stream:**
```
Token(LET, 'let', 1:1)
Token(IDENT, 'x', 1:5)
Token(ASSIGN, '=', 1:7)
Token(INTEGER, '5', 1:9)
Token(SEMICOLON, ';', 1:10)
...
```

**MiniLang Dialect IR (pre-opt):**
```
%0 = minilang.constant() {'value': 5}
minilang.assign(%0) {'name': 'x'}
%1 = minilang.constant() {'value': 10}
minilang.assign(%1) {'name': 'y'}
minilang.print(%2)
```

**LLVM IR:**
```llvm
; MiniLang Compiler — LLVM IR output
@.fmt = private unnamed_addr constant [4 x i8] c"%d\0A\00"
declare i32 @printf(i8* nocapture, ...)

define i32 @main() {
entry:
  %t0 = add i32 0, 5
  store i32 %t0, i32* %var.x
  %t1 = add i32 0, 10
  store i32 %t1, i32* %var.y
  %t2 = add i32 %t0, %t1
  ...
  call i32 (i8*, ...) @printf(i8* %fmt_ptr, i32 %t2)
  ret i32 0
}
```

**Program output:**
```
15
```

---

## Running Tests

```bash
source .venv/bin/activate
pytest tests/ -v
```

## Running Evaluation

```bash
# Optimized (default)
python evaluate.py

# Baseline — no optimization
python evaluate.py --baseline
```

---

## Error Handling Example

```bash
python minilangc.py testcases/invalid_case.mini
```

Output:
```
error: Parse error at 2:1 (got PRINT 'print') — Expected SEMICOLON
```

---

## Design & Architecture

See [DESIGN.md](DESIGN.md) for design decisions and architecture diagrams.
See [IMPLEMENTATION.md](IMPLEMENTATION.md) for per-component implementation details.
See [EVALUATION.md](EVALUATION.md) for benchmark results.

---

## Authors

MiniLang Compiler — University Compiler Design Project  
Built with Python, xDSL-style dialect IR, MLIR, and LLVM.
