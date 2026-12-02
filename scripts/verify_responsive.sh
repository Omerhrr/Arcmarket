#!/usr/bin/env bash
# Verify no horizontal scroll on all pages (mobile) + desktop sanity.
set -u
cd /home/z/my-project
setsid bash scripts/dev.sh > /tmp/devsh.log 2>&1 < /dev/null &
for i in $(seq 1 120); do curl -s -m 2 -o /dev/null http://127.0.0.1:3000/ 2>/dev/null && break; sleep 1; done
SLUG=$(curl -s "http://127.0.0.1:8000/api/markets?limit=1" | python3 -c "import sys,json;print(json.load(sys.stdin)['markets'][0]['slug'])")

check() {
  agent-browser open "$1" --timeout 60000 >/dev/null
  sleep 1
  agent-browser eval "document.documentElement.scrollWidth + '/' + document.documentElement.clientWidth"
}

echo "=== MOBILE 375 ==="
agent-browser set viewport 375 812 >/dev/null
for p in / /market/$SLUG /portfolio /leaderboard /activity /rewards /create; do
  printf "%-22s %s\n" "$p" "$(check http://127.0.0.1:3000$p)"
done
agent-browser open http://127.0.0.1:3000/ --timeout 60000 >/dev/null; sleep 1
agent-browser screenshot /tmp/ui/mobile_home_fixed.png >/dev/null

echo "=== DESKTOP 1440 ==="
agent-browser set viewport 1440 900 >/dev/null
printf "%-22s %s\n" "/" "$(check http://127.0.0.1:3000/)"
printf "%-22s %s\n" "/market/$SLUG" "$(check http://127.0.0.1:3000/market/$SLUG)"
agent-browser open http://127.0.0.1:3000/ --timeout 60000 >/dev/null; sleep 1
agent-browser screenshot /tmp/ui/desktop_home_fixed.png >/dev/null
echo "=== errors ==="
agent-browser errors | head -4
echo DONE
