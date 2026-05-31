# MiniLang Compiler — Viva Preparation

## Frequently Asked Questions

---

### 1. What is xDSL and how does it relate to MLIR?

**Answer:**  
xDSL is a Python-native framework that reimplements the MLIR (Multi-Level Intermediate Representation) infrastructure. MLIR is a compiler framework from LLVM that allows defining custom "dialects" — sets of operations with types, attributes, and lowering patterns. xDSL provides the same extensibility but in Python, making it easier to prototype and teach.

In this project, the `MiniLang` dialect is implemented following xDSL's design — `MLOp` corresponds to xDSL's `Operation`, `MiniLangIR` corresponds to a `Region`/`Block`, and `attrs` corresponds to MLIR `Attributes`. The architecture would map directly to real xDSL Operations with minimal changes.

---

### 2. What is a dialect in MLIR/xDSL?

**Answer:**  
A dialect is a namespace containing a set of operations, types, and attributes that model a specific level of abstraction. For example:
- `arith` dialect: integer and floating-point arithmetic
- `scf` dialect: structured control flow (if, for, while)
- `func` dialect: function definitions and calls
- `minilang` dialect (ours): high-level MiniLang constructs before lowering

Dialects allow different levels of abstraction to coexist in the same IR, making progressive lowering possible.

---

### 3. What is SSA form and why is it used?

**Answer:**  
Static Single Assignment (SSA) form is an IR property where every value is defined exactly once. In our IR:
```
%0 = minilang.constant() {value = 5}
%1 = minilang.constant() {value = 7}
%2 = minilang.add(%0, %1)
```
Each `%n` is written exactly once. SSA simplifies optimization because:
- Use-def chains are explicit and trivially computed.
- Dead code elimination just checks if a result is used.
- Constant propagation just substitutes the definition.

---

### 4. How does constant folding work in your compiler?

**Answer:**  
The constant folding pass does a single forward pass over all operations. It maintains a dictionary mapping SSA value names to their compile-time integer values. When it encounters an arithmetic operation (`add`, `sub`, `mul`, `div`) where both operands are in the dictionary, it replaces the operation with a new `minilang.constant` holding the computed result. The original SSA name is preserved on the new constant so downstream uses don't need to be rewritten.

---

### 5. What is Dead Code Elimination (DCE) and when does it help?

**Answer:**  
DCE removes operations whose results are never used. It collects the set of all SSA names that appear as operands anywhere in the program (the "live" set), then removes any pure operation (constant, arithmetic, comparison) whose result is not in that set.

DCE is especially effective after constant folding — folding often leaves behind intermediate constants that are no longer needed (e.g., the input operands to a folded expression).

---

### 6. What is lowering in compiler terminology?

**Answer:**  
Lowering is the process of translating operations from a higher-level dialect to a lower-level one that is closer to the machine. In this compiler:

1. **MiniLang → MLIR standard dialects**: High-level operations like `minilang.print` are replaced by `func.call @printf`, and `minilang.add` becomes `arith.addi`.
2. **MLIR standard dialects → LLVM IR**: `arith.addi` becomes `add i32`, structured control flow becomes basic blocks with `br` instructions.

Each lowering step makes the program more concrete and closer to what the hardware executes.

---

### 7. What is LLVM IR and how does it differ from assembly?

**Answer:**  
LLVM IR is a typed, SSA-form, platform-independent intermediate representation. Unlike assembly, it:
- Is not tied to a specific CPU architecture.
- Has an infinite register set (unlimited virtual registers).
- Has typed values (e.g., `i32`, `i1`, `i8*`).
- Includes structured control flow (basic blocks, `br`, `call`).

The LLVM backend translates LLVM IR to machine-specific assembly. `lli` can JIT-interpret LLVM IR directly.

---

### 8. Why do you use `alloca` for variables instead of global registers?

**Answer:**  
`alloca` allocates a slot on the stack. In LLVM IR, variables with mutable values (like MiniLang variables that can be reassigned) are typically modeled as stack allocations accessed via `store`/`load`. This is the simplest correct approach. The LLVM `mem2reg` pass would then promote these to register-based SSA form — a standard optimization that LLVM itself performs.

---

### 9. What is the difference between `arith.cmpi` and `icmp` in LLVM IR?

**Answer:**  
`arith.cmpi` is the MLIR standard dialect comparison — it takes a predicate string (`eq`, `slt`, etc.) and two `i32` operands and returns an `i1` (single-bit boolean).

`icmp` is the LLVM IR equivalent. In our LLVM lowering, we also insert a `zext i1 to i32` to convert the boolean result to an `i32`, because MiniLang represents booleans as integers (compatible with the `trunc i32 to i1` we use in conditional branches).

---

### 10. How does the `if` statement lower to LLVM IR?

**Answer:**  
An if statement becomes three basic blocks:
1. `if_then`: the then-branch body, ending with `br %if_end`
2. `if_else` (optional): the else-branch body, ending with `br %if_end`
3. `if_end`: the continuation

The condition is truncated from `i32` to `i1` and used in a `br i1 %cond, label %if_then, label %if_else` instruction before the blocks.

---

### 11. How does the `while` loop lower to LLVM IR?

**Answer:**  
A while loop becomes three basic blocks:
1. `while_cond`: evaluates the condition; branches to `while_body` or `while_end`
2. `while_body`: executes the loop body; unconditionally branches back to `while_cond`
3. `while_end`: the continuation after the loop

The condition re-evaluation on each iteration is naturally handled by putting the condition-computing instructions in the `while_cond` block.

---

### 12. Why is operator precedence important and how do you implement it?

**Answer:**  
Operator precedence determines how expressions like `2 + 3 * 4` are parsed. Without precedence rules, this could be interpreted as `(2+3)*4 = 20` or `2+(3*4) = 14`. Standard math says `*` binds tighter than `+`, so the correct answer is `14`.

In the recursive-descent parser, precedence is encoded structurally:
- `expr` handles `+` and `-` (lower precedence)
- `term` handles `*` and `/` (higher precedence)
- `factor` handles atoms and parentheses (highest precedence)

Because `term` is called recursively from `expr`, multiplication is always grouped first.

---

### 13. What does the `--dump-opt-ir` flag show and why is it useful?

**Answer:**  
It shows the MiniLang dialect IR after optimization passes have run. Comparing `--dump-ir` (pre-opt) with `--dump-opt-ir` (post-opt) directly demonstrates the effect of constant folding and DCE — you can count the operations and see which ones were folded or eliminated. This is key for evaluation.

---

### 14. What is a Region in MLIR/xDSL and how do you use it?

**Answer:**  
A Region is a container for a sequence of operations (one or more Blocks). In MLIR, regions are used to represent the body of structured control flow (`if`, `for`, `while`), function bodies, and module bodies.

In this compiler, `MiniLangIR` acts as a region. When the IR builder emits an `IfOp`, it creates two sub-`MiniLangIR` containers (then-region, else-region) and passes them as nested regions in the `MLOp`. This mirrors exactly how xDSL's `Region` is used in real MLIR dialects.

---

### 15. Why doesn't constant folding eliminate the while loop variables?

**Answer:**  
Constant folding only folds operations where **both operands are compile-time constants**. In a while loop like `while (n > 0)`, the variable `n` is loaded from memory — its value depends on runtime behavior (previous iterations). Since the IR builder emits a `minilang.var` (load) for `n`, its SSA value is not in the compile-time constants map, so the comparison cannot be folded.

This is correct and expected: optimizing loop conditions requires more advanced techniques like loop unrolling or interval analysis.

---

### 16. What would be needed to add a new data type (e.g., boolean)?

**Answer:**  
1. **Lexer**: Add keyword tokens `true`, `false`.
2. **AST**: Add a `BoolLit` node.
3. **Parser**: Recognize `true`/`false` in `factor`.
4. **Dialect**: Add a `BoolConstantOp`, or extend `ConstantOp` with a type attribute.
5. **IR Builder**: Emit `BoolConstantOp` for `BoolLit` nodes.
6. **MLIR Lowering**: Map to `arith.constant 1 : i1` or `arith.constant 0 : i1`.
7. **LLVM Lowering**: Use `i1` instead of `i32` for boolean SSA values.

This demonstrates the extensibility of the dialect approach — each layer has a clear boundary.

---

### 17. What is the difference between `func.call` in MLIR and `call` in LLVM IR?

**Answer:**  
- `func.call @printf(...)` is the MLIR `func` dialect operation — it's typed, uses MLIR types (`(i32) -> ()`), and references functions defined in the same module.
- `call i32 (i8*, ...) @printf(...)` is the LLVM IR instruction — it uses LLVM types and the variadic calling convention is explicit in the type.

The MLIR `func` dialect's `call` lowers to LLVM's `call` during the `mlir-translate` step.

---

### 18. How would you add a real xDSL backend to this compiler?

**Answer:**  
The `src/dialect/` module would be replaced with proper xDSL classes:

```python
from xdsl.irdl import irdl_op_definition, OpDef, operand_def, result_def, attr_def
from xdsl.dialects.builtin import IntegerType, IntegerAttr

@irdl_op_definition
class AddOp(Operation):
    name = "minilang.add"
    lhs = operand_def(IntegerType)
    rhs = operand_def(IntegerType)
    result = result_def(IntegerType)
```

The IR builder would then use xDSL's `MLContext` and `Builder` to insert operations. Lowering would use xDSL's `PatternRewriter` and `ConversionPattern` infrastructure. The compilation pipeline remains identical — only the IR implementation changes.

---

### 19. What are the limitations of this compiler?

**Answer:**  
- **No type system**: only `i32` integers — no floats, strings, arrays, or structs.
- **No functions**: only a single implicit `main` function.
- **No scoping**: variable names are flat; shadowing is not handled.
- **No runtime checks**: division by zero, stack overflow are not caught.
- **Single-pass constant folding**: multi-pass or dataflow-based folding would catch more cases (e.g., after variable propagation).
- **No register allocation**: uses stack allocations for all variables (LLVM's `mem2reg` would optimize these).

---

### 20. What are the most important software engineering practices demonstrated in this project?

**Answer:**  
1. **Separation of concerns**: each stage (lex, parse, IR build, optimize, lower) is isolated in its own module.
2. **Visitor pattern**: the IR builder and any future analysis passes use the visitor pattern, making it easy to add new AST node types without touching existing passes.
3. **Pass manager**: the `PassManager` class composes optimization passes as a pipeline, mirroring real compiler infrastructure.
4. **Testability**: every component has unit tests; the compiler driver always returns a result struct instead of throwing, making test assertions simple.
5. **Measurable evaluation**: the `evaluate.py` script produces quantitative metrics, not just "it works".
6. **Reproducible build**: `build.sh` creates a virtual environment, installs all dependencies, and validates the installation — one command to get a working compiler.
