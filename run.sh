#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
RED='\033[0;31m'
BOLD='\033[1m'
NC='\033[0m'

log()  { echo -e "${CYAN}[pipeline]${NC} $*"; }
ok()   { echo -e "${GREEN}[ok]${NC} $*"; }
warn() { echo -e "${YELLOW}[warn]${NC} $*"; }
err()  { echo -e "${RED}[error]${NC} $*" >&2; }

# ── .env check ───────────────────────────────────────────────────────────────
if [[ ! -f "$ROOT/.env" ]]; then
    warn ".env not found — copying from .env.example"
    cp "$ROOT/.env.example" "$ROOT/.env"
    err "Fill in GROQ_API_KEY, GOOGLE_API_KEY, TAVILY_API_KEY in $ROOT/.env, then re-run."
    exit 1
fi

# shellcheck source=/dev/null
source "$ROOT/.env"

# ── Required env var validation ───────────────────────────────────────────────
missing=()
for v in GROQ_API_KEY GOOGLE_API_KEY TAVILY_API_KEY; do
    [[ -z "${!v:-}" ]] && missing+=("$v")
done
if [[ ${#missing[@]} -gt 0 ]]; then
    err "Missing required env vars: ${missing[*]}"
    err "Fill them in $ROOT/.env, then re-run."
    exit 1
fi
ok "All required API keys present"

# ── Backend setup ─────────────────────────────────────────────────────────────
log "Setting up Python virtual environment…"
cd "$BACKEND"

if [[ ! -d ".venv" ]]; then
    python3 -m venv .venv
    ok "venv created"
fi

# shellcheck source=/dev/null
source .venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt || { err "pip install failed"; exit 1; }
ok "Python dependencies installed"

log "Installing Playwright Chromium browser…"
playwright install chromium --with-deps --quiet
ok "Chromium ready"

deactivate

# ── Frontend setup ────────────────────────────────────────────────────────────
log "Installing Node.js dependencies…"
cd "$FRONTEND"

if [[ ! -d "node_modules" ]]; then
    npm install --silent || { err "npm install failed"; exit 1; }
fi
ok "Node dependencies installed"

# ── Cleanup handler — kills the entire process group ─────────────────────────
cleanup() {
    echo ""
    log "Shutting down all processes…"
    # Kill all processes in this script's process group (includes Chromium children)
    kill 0 2>/dev/null || true
    ok "All stopped. Goodbye."
}
trap cleanup INT TERM EXIT

# ── Launch all three processes ────────────────────────────────────────────────
log "Launching servers + monitor agent…"

# 1. FastAPI backend
(
    cd "$BACKEND"
    source .venv/bin/activate
    uvicorn main:app --reload --host 0.0.0.0 --port 8000 2>&1 | sed "s/^/$(printf "${CYAN}")[backend]$(printf "${NC}") /"
) &

# 2. React frontend
(
    cd "$FRONTEND"
    npm run dev 2>&1 | sed "s/^/$(printf "${GREEN}")[frontend]$(printf "${NC}") /"
) &

# ── Backend health check before continuing ────────────────────────────────────
log "Waiting for backend to be healthy…"
for i in $(seq 1 20); do
    if curl -sf http://localhost:8000/health > /dev/null 2>&1; then
        ok "Backend healthy"
        break
    fi
    if [[ $i -eq 20 ]]; then
        err "Backend did not start in time. Check logs above."
        exit 1
    fi
    sleep 1
done

# 3. Monitor agent — starts after backend is confirmed healthy
(
    cd "$BACKEND"
    source .venv/bin/activate
    python monitor_agent.py 2>&1 | sed "s/^/$(printf "${YELLOW}")[monitor]$(printf "${NC}") /"
) &

echo ""
echo -e "${GREEN}${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "  Backend API    → ${CYAN}http://localhost:8000${NC}"
echo -e "  API Docs       → ${CYAN}http://localhost:8000/docs${NC}"
echo -e "  Frontend UI    → ${CYAN}http://localhost:3000${NC}"
echo -e "  Monitor Agent  → ${YELLOW}watching logs every 30s${NC}"
echo -e "${GREEN}${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "  Press Ctrl+C to stop everything."
echo ""

wait
