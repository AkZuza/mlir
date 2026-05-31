# MiniLang Compiler — Demo Script

This script walks through the complete compiler pipeline step by step.

---

## Setup

```bash
cd project
./build.sh          # installs deps, validates environment
source .venv/bin/activate
```

---

## Demo 1: Full pipeline walkthrough

```bash
./run.sh --demo
```

This runs `testcases/testcase1.mini` through all stages and prints each one.

### Source program

```mini
// testcases/testcase1.mini
let x = 5;
let y = 10;
let z = x + y;
print(z);
```

### Expected token stream output

```
Token(LET, 'let', 1:1)
Token(IDENT, 'x', 1:5)
Token(ASSIGN, '=', 1:7)
Token(INTEGER, '5', 1:9)
Token(SEMICOLON, ';', 1:10)
Token(LET, 'let', 2:1)
Token(IDENT, 'y', 2:5)
...
```

### Expected AST output

```
Program
  LetDecl(x)
    IntLit(5)
  LetDecl(y)
    IntLit(10)
  LetDecl(z)
    BinOp(+)
      Var(x)
      Var(y)
  Print
    Var(z)
```

### Expected MiniLang dialect IR (pre-opt)

```
%0 = minilang.constant() {'value': 5}
minilang.assign(%0) {'name': 'x'}
%1 = minilang.constant() {'value': 10}
minilang.assign(%1) {'name': 'y'}
%2 = minilang.add(%0, %1)
minilang.assign(%2) {'name': 'z'}
minilang.print(%2)
```

### Expected optimized IR (post-opt)

Note: `z = x + y` where x=5 and y=10 are variables, not literals — so the add
cannot be folded at the dialect level (values flow through `assign`). DCE
removes nothing either. Folding would only occur if z were assigned a literal
arithmetic expression.

### Expected MLIR lowering

```mlir
module {
  func.func @main() -> i32 {
    %0 = arith.constant 5 : i32
    %mem_x = memref.alloca() : memref<i32>
    memref.store %0, %mem_x[] : memref<i32>
    %1 = arith.constant 10 : i32
    %mem_y = memref.alloca() : memref<i32>
    memref.store %1, %mem_y[] : memref<i32>
    %2 = arith.addi %0, %1 : i32
    %mem_z = memref.alloca() : memref<i32>
    memref.store %2, %mem_z[] : memref<i32>
    func.call @printf(%2) : (i32) -> ()
    %ret = arith.constant 0 : i32
    return %ret : i32
  }
}
```

### Expected LLVM IR

```llvm
; MiniLang Compiler — LLVM IR output
@.fmt = private unnamed_addr constant [4 x i8] c"%d\0A\00"
declare i32 @printf(i8* nocapture, ...)

define i32 @main() {
entry:
  %t0 = add i32 0, 5
  %var.x = alloca i32
  store i32 %t0, i32* %var.x
  %t1 = add i32 0, 10
  %var.y = alloca i32
  store i32 %t1, i32* %var.y
  %t2 = add i32 %t0, %t1
  %var.z = alloca i32
  store i32 %t2, i32* %var.z
  %t3 = getelementptr [4 x i8], [4 x i8]* @.fmt, i32 0, i32 0
  call i32 (i8*, ...) @printf(i8* %t3, i32 %t2)
  ret i32 0
}
```

---

## Demo 2: Constant folding demonstration

```bash
python minilangc.py testcases/testcase3.mini --dump-ir --dump-opt-ir --stats
```

Source: `testcases/testcase3.mini`
```mini
let x = 2 + 3 * 4;     // 14
let y = (2 + 3) * 4;   // 20
let z = x + y - 1;
```

**Before opt**: ~12 operations  
**After opt**: ~6 operations (constants folded, dead intermediates eliminated)  
**Fold count**: printed in stats

---

## Demo 3: Optimization comparison

```bash
# Baseline (no optimization)
python minilangc.py testcases/testcase5.mini --dump-ir --no-opt --stats

# Optimized
python minilangc.py testcases/testcase5.mini --dump-opt-ir --stats
```

---

## Demo 4: Error handling

```bash
python minilangc.py testcases/invalid_case.mini
```

Expected output:
```
error: Parse error at 2:1 (got PRINT 'print') — Expected expression
```

Exits with code 1 — verifiable with `echo $?`

---

## Demo 5: Execute with lli (if LLVM installed)

```bash
python minilangc.py testcases/testcase1.mini --run
```

Expected output: `15`

Or manually:
```bash
python minilangc.py testcases/testcase1.mini --emit-llvm /tmp/out.ll
lli /tmp/out.ll
```

---

## Demo 6: Full automated evaluation

```bash
python evaluate.py
```

Runs all test cases and prints a table:
- Op count before/after optimization
- Timing per stage
- Pass/fail status for each test

```bash
python evaluate.py --baseline
```

Same but with no optimization — for direct baseline comparison.

---

## Demo 7: Run unit tests

```bash
pytest tests/ -v
```

Shows all 20+ tests passing with test names and timing.
