#!/usr/bin/env bash
# MiniLang Compiler — run script
#
# Usage:
#   ./run.sh <source.mini>              # Compile and show all stages
#   ./run.sh <source.mini> --no-opt     # Compile without optimization
#   ./run.sh <source.mini> --run        # Compile and execute via lli
#   ./run.sh <source.mini> --llvm-only  # Print LLVM IR only
#   ./run.sh --demo                     # Run built-in demo

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="${SCRIPT_DIR}/.venv/bin/activate"

# Activate virtualenv if present
if [[ -f "$VENV" ]]; then
    source "$VENV"
fi

cd "${SCRIPT_DIR}"

# ── Argument handling ─────────────────────────────────────────────────

if [[ $# -eq 0 ]]; then
    echo "Usage: ./run.sh <source.mini> [--no-opt] [--run] [--llvm-only]"
    echo "       ./run.sh --demo"
    exit 1
fi

if [[ "$1" == "--demo" ]]; then
    echo ""
    echo "============================================================"
    echo "  MiniLang Compiler — Full Pipeline Demo"
    echo "============================================================"
    echo ""
    DEMO_SRC="testcases/testcase1.mini"
    echo "Source program (${DEMO_SRC}):"
    echo "------------------------------------------------------------"
    cat "$DEMO_SRC"
    echo ""
    echo "------------------------------------------------------------"
    echo "Running full pipeline with all stages..."
    echo ""
    python minilangc.py "$DEMO_SRC" \
        --dump-tokens \
        --dump-ast \
        --dump-ir \
        --dump-opt-ir \
        --dump-mlir \
        --dump-llvm \
        --stats
    exit 0
fi

SOURCE="$1"
shift
EXTRA_ARGS=("$@")

if [[ ! -f "$SOURCE" ]]; then
    echo "error: file not found: $SOURCE" >&2
    exit 1
fi

# Check for flags
LLVM_ONLY=false
RUN_FLAG=""
OPT_FLAG=""
for arg in "${EXTRA_ARGS[@]:-}"; do
    case "$arg" in
        --llvm-only) LLVM_ONLY=true ;;
        --run)       RUN_FLAG="--run" ;;
        --no-opt)    OPT_FLAG="--no-opt" ;;
    esac
done

if $LLVM_ONLY; then
    python minilangc.py "$SOURCE" --dump-llvm $OPT_FLAG
else
    echo ""
    echo "============================================================"
    echo "  Compiling: $SOURCE"
    echo "============================================================"
    python minilangc.py "$SOURCE" \
        --dump-tokens \
        --dump-ast \
        --dump-ir \
        --dump-opt-ir \
        --dump-mlir \
        --dump-llvm \
        --stats \
        $OPT_FLAG \
        $RUN_FLAG
fi
