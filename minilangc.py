#!/usr/bin/env python3
"""MiniLang compiler CLI entry point.

Usage:
  python minilangc.py <source.mini> [options]

Options:
  --no-opt          Disable optimization passes
  --dump-tokens     Print token stream
  --dump-ast        Print AST
  --dump-ir         Print MiniLang dialect IR (pre-opt)
  --dump-opt-ir     Print optimized IR
  --dump-mlir       Print lowered MLIR
  --dump-llvm       Print LLVM IR
  --emit-llvm FILE  Write LLVM IR to file
  --run             JIT-execute via lli (requires LLVM tools)
  --stats           Print compilation statistics
  -v, --verbose     Verbose output
"""

import argparse
import subprocess
import sys
import tempfile
import os

# Make sure project root is on the path
sys.path.insert(0, os.path.dirname(__file__))

from src.driver.compiler import Compiler


def main():
    ap = argparse.ArgumentParser(
        prog="minilangc",
        description="MiniLang compiler — frontend → xDSL IR → MLIR → LLVM IR",
    )
    ap.add_argument("source", help="MiniLang source file (.mini)")
    ap.add_argument("--no-opt", action="store_true", help="Disable optimization passes")
    ap.add_argument("--dump-tokens",  action="store_true")
    ap.add_argument("--dump-ast",     action="store_true")
    ap.add_argument("--dump-ir",      action="store_true")
    ap.add_argument("--dump-opt-ir",  action="store_true")
    ap.add_argument("--dump-mlir",    action="store_true")
    ap.add_argument("--dump-llvm",    action="store_true")
    ap.add_argument("--emit-llvm",    metavar="FILE", help="Write LLVM IR to file")
    ap.add_argument("--run",          action="store_true", help="Execute via lli")
    ap.add_argument("--stats",        action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    try:
        with open(args.source) as f:
            source = f.read()
    except FileNotFoundError:
        print(f"error: file not found: {args.source}", file=sys.stderr)
        sys.exit(1)

    compiler = Compiler(optimize=not args.no_opt, verbose=args.verbose)
    result = compiler.compile(source)

    if result.errors:
        for err in result.errors:
            print(f"error: {err}", file=sys.stderr)
        sys.exit(1)

    # ── Output stages ──────────────────────────────────────────────────

    if args.dump_tokens:
        _section("TOKEN STREAM")
        for tok in result.tokens:
            print(f"  {tok}")

    if args.dump_ast:
        _section("ABSTRACT SYNTAX TREE")
        print(repr(result.ast))

    if args.dump_ir:
        _section("MINILANG DIALECT IR (pre-optimization)")
        print(result.ir.to_text())

    if args.dump_opt_ir:
        _section("MINILANG DIALECT IR (post-optimization)")
        print(result.optimized_ir.to_text())

    if args.dump_mlir:
        _section("LOWERED MLIR (standard dialects)")
        print(result.mlir_text)

    if args.dump_llvm or args.emit_llvm or args.run:
        if args.dump_llvm:
            _section("LLVM IR")
            print(result.llvm_ir)

    if args.emit_llvm:
        with open(args.emit_llvm, "w") as f:
            f.write(result.llvm_ir)
        print(f"LLVM IR written to: {args.emit_llvm}")

    if args.run:
        _section("EXECUTION")
        with tempfile.NamedTemporaryFile(suffix=".ll", mode="w", delete=False) as f:
            f.write(result.llvm_ir)
            ll_path = f.name
        try:
            proc = subprocess.run(["lli", ll_path], capture_output=True, text=True)
            if proc.stdout:
                print(proc.stdout, end="")
            if proc.returncode != 0:
                print(f"lli error: {proc.stderr}", file=sys.stderr)
                sys.exit(proc.returncode)
        except FileNotFoundError:
            print("warning: lli not found — LLVM IR generated but not executed", file=sys.stderr)
        finally:
            os.unlink(ll_path)

    if args.stats:
        _section("COMPILATION STATISTICS")
        m = result.metrics
        t = result.timings
        print(f"  IR ops before optimization : {m.get('ir_ops_before', 'N/A')}")
        print(f"  IR ops after  optimization : {m.get('ir_ops_after', 'N/A')}")
        print(f"  Constants folded           : {m.get('folded_ops', 0)}")
        print(f"  Dead ops eliminated        : {m.get('eliminated_ops', 0)}")
        print(f"  Frontend time              : {t.get('frontend_ms', 0):.2f} ms")
        print(f"  IR generation time         : {t.get('ir_gen_ms', 0):.2f} ms")
        print(f"  Optimization time          : {t.get('opt_ms', 0):.2f} ms")
        print(f"  MLIR lowering time         : {t.get('mlir_lower_ms', 0):.2f} ms")
        print(f"  LLVM lowering time         : {t.get('llvm_lower_ms', 0):.2f} ms")
        print(f"  Total compilation time     : {t.get('total_ms', 0):.2f} ms")


def _section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
