#!/usr/bin/env bash
# arcmarket dev startup: FastAPI (8000) + Nuxt (3000)
# The platform runs `bun run dev` (this script) and exposes port 3000.

set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

log() { echo "[arcmarket] $*"; }

# ---------- backend ----------
log "starting FastAPI backend on :8000"
cd "$ROOT/backend"
if [ -f arcmarket.db ]; then
  log "existing database found - keeping it"
else
  log "fresh database - will be seeded on startup"
fi
nohup python3 -m uvicorn main:app --host 127.0.0.1 --port 8000 \
  > "$ROOT/backend/api.log" 2>&1 &
BACK_PID=$!
log "backend pid $BACK_PID (logs: backend/api.log)"

# wait for the API to accept connections
for i in $(seq 1 30); do
  if curl -s -m 2 http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
    log "backend healthy"
    break
  fi
  sleep 1
done

cd "$ROOT"

# ---------- frontend ----------
# If something is already bound to 3000 (stale server), try to free it.
if command -v fuser >/dev/null 2>&1; then
  fuser -k 3000/tcp >/dev/null 2>&1 || true
  sleep 1
fi

log "starting Nuxt on :3000"
exec node node_modules/nuxt/bin/nuxt.mjs dev --port 3000 --host 0.0.0.0
