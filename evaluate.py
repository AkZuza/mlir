#!/usr/bin/env python3
"""Evaluation script — runs all test cases, collects metrics, and prints a report.

Usage:
  python evaluate.py [--baseline]   # --baseline disables optimization for comparison
"""

import sys
import os
import time
import argparse

sys.path.insert(0, os.path.dirname(__file__))

from src.driver.compiler import Compiler
from src.lexer.lexer import LexerError
from src.parser.parser import ParseError

TESTCASES = [
    ("testcases/testcase1.mini", "Basic addition", True, 15),
    ("testcases/testcase2.mini", "Multiple variables", True, None),
    ("testcases/testcase3.mini", "Nested expressions", True, None),
    ("testcases/testcase4.mini", "If statement", True, None),
    ("testcases/testcase5.mini", "Complex arithmetic", True, None),
    ("testcases/testcase6.mini", "While loop", True, None),
    ("testcases/invalid_case.mini", "Syntax error (expected fail)", False, None),
]

WIDTH = 72


def run_evaluation(optimize: bool):
    print("=" * WIDTH)
    mode = "OPTIMIZED" if optimize else "BASELINE (no optimization)"
    print(f"  MiniLang Compiler — Evaluation Report [{mode}]")
    print("=" * WIDTH)

    compiler = Compiler(optimize=optimize)
    rows = []
    total_before = 0
    total_after = 0
    total_folded = 0
    total_eliminated = 0

    for path, description, should_succeed, _ in TESTCASES:
        try:
            with open(path) as f:
                source = f.read()
        except FileNotFoundError:
            print(f"SKIP  {path} (file not found)")
            continue

        t_start = time.perf_counter()
        result = compiler.compile(source)
        elapsed = (time.perf_counter() - t_start) * 1000

        if should_succeed:
            ok = not result.errors
            status = "PASS" if ok else "FAIL"
        else:
            # Expect a compile error
            ok = bool(result.errors)
            status = "PASS (error caught)" if ok else "FAIL (expected error)"

        m = result.metrics
        t = result.timings

        before = m.get("ir_ops_before", 0)
        after  = m.get("ir_ops_after", 0)
        folded = m.get("folded_ops", 0)
        elim   = m.get("eliminated_ops", 0)

        total_before     += before
        total_after      += after
        total_folded     += folded
        total_eliminated += elim

        rows.append({
            "path": path,
            "description": description,
            "status": status,
            "before": before,
            "after": after,
            "folded": folded,
            "elim": elim,
            "total_ms": t.get("total_ms", elapsed),
            "frontend_ms": t.get("frontend_ms", 0),
            "opt_ms": t.get("opt_ms", 0),
            "lower_ms": t.get("mlir_lower_ms", 0) + t.get("llvm_lower_ms", 0),
            "errors": result.errors,
            "should_succeed": should_succeed,
        })

    # ── Results table ─────────────────────────────────────────────────
    print(f"\n{'#':<4} {'Test':<32} {'Status':<24} {'Ops↓':<6} {'Ops↑':<6} {'Time(ms)':<10}")
    print("-" * WIDTH)
    for i, r in enumerate(rows, 1):
        before_str = str(r["before"]) if r["before"] else "-"
        after_str  = str(r["after"])  if r["after"]  else "-"
        print(f"{i:<4} {r['description']:<32} {r['status']:<24} {before_str:<6} {after_str:<6} {r['total_ms']:.2f}")
        if r["errors"] and r["should_succeed"]:
            for err in r["errors"]:
                print(f"       ERROR: {err}")

    # ── Timing breakdown ──────────────────────────────────────────────
    print(f"\n{'Compilation Timing Breakdown':}")
    print("-" * WIDTH)
    print(f"{'#':<4} {'Test':<32} {'Frontend':<12} {'Opt':<12} {'Lowering':<12} {'Total':<10}")
    print("-" * WIDTH)
    for i, r in enumerate(rows, 1):
        print(f"{i:<4} {r['description']:<32} {r['frontend_ms']:.2f}ms{'':<5} {r['opt_ms']:.2f}ms{'':<5} {r['lower_ms']:.2f}ms{'':<5} {r['total_ms']:.2f}ms")

    # ── Optimization summary ───────────────────────────────────────────
    if optimize:
        print(f"\n{'Optimization Summary':}")
        print("-" * WIDTH)
        reduction = total_before - total_after
        pct = (reduction / total_before * 100) if total_before else 0
        print(f"  Total IR ops before optimization : {total_before}")
        print(f"  Total IR ops after  optimization : {total_after}")
        print(f"  Total ops removed                : {reduction}  ({pct:.1f}% reduction)")
        print(f"  Constants folded                 : {total_folded}")
        print(f"  Dead ops eliminated              : {total_eliminated}")

    # ── Pass/fail summary ─────────────────────────────────────────────
    passed = sum(1 for r in rows if "PASS" in r["status"])
    failed = len(rows) - passed
    print(f"\n{'Summary':}")
    print("-" * WIDTH)
    print(f"  Tests run    : {len(rows)}")
    print(f"  Passed       : {passed}")
    print(f"  Failed       : {failed}")
    print("=" * WIDTH)

    return failed == 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true",
                    help="Disable optimization (baseline mode)")
    args = ap.parse_args()

    ok = run_evaluation(optimize=not args.baseline)
    sys.exit(0 if ok else 1)
