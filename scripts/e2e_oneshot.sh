#!/usr/bin/env bash
# One-shot E2E: start stack, smoke-test API, drive UI with agent-browser.
# Everything must happen inside a single sandbox call - processes die at call end.
set -u
cd /home/z/my-project
mkdir -p /tmp/ui

echo "=== 1. start stack ==="
setsid bash scripts/dev.sh > /tmp/devsh.log 2>&1 < /dev/null &
for i in $(seq 1 120); do
  curl -s -m 2 -o /dev/null http://127.0.0.1:3000/ 2>/dev/null && { echo "stack up after ${i}s"; break; }
  sleep 1
done
curl -s -m 3 http://127.0.0.1:8000/api/health || { echo "FATAL: backend not healthy"; exit 1; }
echo

echo "=== 2. fetch market slug + demo token ==="
SLUG=$(curl -s "http://127.0.0.1:8000/api/markets?limit=5" | python3 -c "import sys,json;print(json.load(sys.stdin)['markets'][0]['slug'])")
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/auth/demo-login | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
echo "SLUG=$SLUG TOKEN_LEN=${#TOKEN}"

echo "=== 3. backend smoke test ==="
python3 scripts/test_backend.py 2>&1 | tail -12 || true

echo "=== 4. browser: homepage ==="
agent-browser set viewport 1440 900 >/dev/null
agent-browser open http://127.0.0.1:3000/ --timeout 60000
agent-browser wait --load networkidle >/dev/null 2>&1
agent-browser screenshot /tmp/ui/home.png
agent-browser snapshot -i -c > /tmp/ui/home.txt 2>&1
echo "homepage title: $(agent-browser get title)"

echo "=== 5. login via localStorage token ==="
agent-browser storage local set arc_token "$TOKEN" >/dev/null

echo "=== 6. browser: market page ==="
agent-browser open "http://127.0.0.1:3000/market/$SLUG" --timeout 60000
agent-browser wait --load networkidle >/dev/null 2>&1
sleep 1
agent-browser screenshot /tmp/ui/market.png
agent-browser snapshot -i -c > /tmp/ui/market.txt 2>&1

echo "=== 7. page errors ==="
agent-browser errors | head -8
agent-browser console | grep -iE "error|warn" | head -5
echo "=== DONE ==="
