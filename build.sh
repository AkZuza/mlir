#!/usr/bin/env bash
# MiniLang Compiler — build and environment validation script
# Usage: ./build.sh

set -euo pipefail

BOLD="\033[1m"
GREEN="\033[32m"
RED="\033[31m"
YELLOW="\033[33m"
RESET="\033[0m"

pass() { echo -e "  ${GREEN}[PASS]${RESET} $1"; }
fail() { echo -e "  ${RED}[FAIL]${RESET} $1"; FAILURES=$((FAILURES+1)); }
warn() { echo -e "  ${YELLOW}[WARN]${RESET} $1"; }
info() { echo -e "  ${BOLD}....${RESET}  $1"; }

FAILURES=0

echo ""
echo -e "${BOLD}================================================${RESET}"
echo -e "${BOLD}  MiniLang Compiler — Build & Validation${RESET}"
echo -e "${BOLD}================================================${RESET}"
echo ""

# ── Step 1: Python version ────────────────────────────────────────────
echo -e "${BOLD}[1/5] Checking Python version...${RESET}"
if command -v python3 &>/dev/null; then
    PY_VER=$(python3 --version 2>&1)
    MAJOR=$(python3 -c "import sys; print(sys.version_info.major)")
    MINOR=$(python3 -c "import sys; print(sys.version_info.minor)")
    if [[ "$MAJOR" -ge 3 && "$MINOR" -ge 9 ]]; then
        pass "$PY_VER"
    else
        fail "$PY_VER (need 3.9+)"
    fi
else
    fail "python3 not found"
fi
echo ""

# ── Step 2: pip / virtual environment ─────────────────────────────────
echo -e "${BOLD}[2/5] Setting up Python environment...${RESET}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${SCRIPT_DIR}/.venv"

if [[ ! -d "$VENV_DIR" ]]; then
    info "Creating virtual environment at .venv"
    python3 -m venv "$VENV_DIR"
    pass "Virtual environment created"
else
    pass "Virtual environment already exists"
fi

# Activate
source "${VENV_DIR}/bin/activate"

info "Installing / upgrading pip..."
pip install --quiet --upgrade pip

info "Installing Python dependencies from requirements.txt..."
if pip install --quiet -r "${SCRIPT_DIR}/requirements.txt"; then
    pass "Python dependencies installed"
else
    fail "Failed to install Python dependencies"
fi
echo ""

# ── Step 3: Optional LLVM tools ───────────────────────────────────────
echo -e "${BOLD}[3/5] Checking optional LLVM tools...${RESET}"
for tool in lli llc clang opt; do
    if command -v "$tool" &>/dev/null; then
        VER=$($tool --version 2>&1 | head -1)
        pass "$tool — $VER"
    else
        warn "$tool not found (optional — needed for --run mode)"
    fi
done
echo ""

# ── Step 4: Validate compiler module imports ──────────────────────────
echo -e "${BOLD}[4/5] Validating compiler module imports...${RESET}"
cd "${SCRIPT_DIR}"

python3 -c "from src.lexer import Lexer, TokenType; print('  lexer OK')"       && pass "src.lexer" || fail "src.lexer"
python3 -c "from src.parser import Parser; print('  parser OK')"               && pass "src.parser" || fail "src.parser"
python3 -c "from src.ast.nodes import Program; print('  ast OK')"              && pass "src.ast" || fail "src.ast"
python3 -c "from src.dialect import MiniLangDialect; print('  dialect OK')"    && pass "src.dialect" || fail "src.dialect"
python3 -c "from src.passes import PassManager; print('  passes OK')"          && pass "src.passes" || fail "src.passes"
python3 -c "from src.lowering import MLIRLowering; print('  lowering OK')"     && pass "src.lowering" || fail "src.lowering"
python3 -c "from src.driver import Compiler; print('  driver OK')"             && pass "src.driver" || fail "src.driver"
echo ""

# ── Step 5: Smoke test ─────────────────────────────────────────────────
echo -e "${BOLD}[5/5] Running smoke test...${RESET}"
SMOKE_SRC="let x = 5; let y = 10; let z = x + y; print(z);"
SMOKE_OUT=$(python3 -c "
import sys
sys.path.insert(0, '.')
from src.driver.compiler import Compiler
r = Compiler().compile('${SMOKE_SRC}')
if r.errors:
    print('ERROR:', r.errors[0])
    sys.exit(1)
else:
    print('LLVM IR lines:', len(r.llvm_ir.splitlines()))
    print('Ops before opt:', r.metrics['ir_ops_before'])
    print('Ops after  opt:', r.metrics['ir_ops_after'])
")
if [[ $? -eq 0 ]]; then
    pass "Smoke test passed"
    echo "$SMOKE_OUT" | sed 's/^/    /'
else
    fail "Smoke test failed: $SMOKE_OUT"
fi
echo ""

# ── Summary ────────────────────────────────────────────────────────────
echo -e "${BOLD}================================================${RESET}"
if [[ "$FAILURES" -eq 0 ]]; then
    echo -e "${GREEN}${BOLD}  BUILD SUCCESSFUL${RESET}"
    echo ""
    echo "  Run the compiler:"
    echo "    source .venv/bin/activate"
    echo "    python minilangc.py testcases/testcase1.mini --dump-llvm --stats"
    echo ""
    echo "  Run all tests:"
    echo "    pytest tests/ -v"
    echo ""
    echo "  Run evaluation:"
    echo "    python evaluate.py"
else
    echo -e "${RED}${BOLD}  BUILD FAILED — $FAILURES error(s)${RESET}"
    exit 1
fi
echo -e "${BOLD}================================================${RESET}"
echo ""
