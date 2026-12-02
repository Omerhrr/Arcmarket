#!/usr/bin/env bash
# One-shot E2E #2: trade via UI, verify portfolio, mobile + footer checks.
set -u
cd /home/z/my-project
mkdir -p /tmp/ui

echo "=== start stack ==="
setsid bash scripts/dev.sh > /tmp/devsh.log 2>&1 < /dev/null &
for i in $(seq 1 120); do
  curl -s -m 2 -o /dev/null http://127.0.0.1:3000/ 2>/dev/null && { echo "stack up after ${i}s"; break; }
  sleep 1
done

SLUG=$(curl -s "http://127.0.0.1:8000/api/markets?limit=1" | python3 -c "import sys,json;print(json.load(sys.stdin)['markets'][0]['slug'])")
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/auth/demo-login | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
echo "SLUG=$SLUG"

agent-browser set viewport 1440 900 >/dev/null
agent-browser open http://127.0.0.1:3000/ --timeout 60000 >/dev/null
agent-browser storage local set arc_token "$TOKEN" >/dev/null
agent-browser open "http://127.0.0.1:3000/market/$SLUG" --timeout 60000 >/dev/null
agent-browser wait --load networkidle >/dev/null 2>&1
sleep 1

echo "=== trade flow: buy 100 YES shares ==="
agent-browser find first 'input[placeholder*="Number of shares"]' fill "100" 2>&1 | head -2
sleep 1
agent-browser find role button click --name "Buy YES" 2>&1 | head -2
sleep 2
agent-browser screenshot /tmp/ui/after_trade.png
echo "--- toast/error text visible? ---"
agent-browser snapshot -c 2>/dev/null | grep -iE "order|filled|toast|insufficient|error|success" | head -6

echo "=== portfolio ==="
agent-browser open http://127.0.0.1:3000/portfolio --timeout 60000 >/dev/null
agent-browser wait --load networkidle >/dev/null 2>&1
sleep 1
agent-browser screenshot /tmp/ui/portfolio.png
agent-browser snapshot -c 2>/dev/null > /tmp/ui/portfolio.txt
grep -iE "btc-150k|shares|avg|value|p/l|pnl|yes" /tmp/ui/portfolio.txt | head -8

echo "=== mobile check (375x812) ==="
agent-browser set viewport 375 812 >/dev/null
agent-browser open http://127.0.0.1:3000/ --timeout 60000 >/dev/null
agent-browser wait --load networkidle >/dev/null 2>&1
sleep 1
agent-browser screenshot /tmp/ui/mobile_home.png
agent-browser eval "document.documentElement.scrollWidth <= window.innerWidth ? 'NO_HSCROLL' : 'HSCROLL!'"
agent-browser open http://127.0.0.1:3000/portfolio --timeout 60000 >/dev/null
sleep 1
agent-browser screenshot /tmp/ui/mobile_portfolio.png

echo "=== console errors (homepage visit) ==="
agent-browser errors | head -6
echo "=== DONE ==="
