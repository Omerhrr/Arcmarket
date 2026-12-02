"""arcmarket backend end-to-end smoke test (server lifecycle handled by caller)."""
import json
import urllib.request

BASE = "http://127.0.0.1:8000/api"
failures = []


def req(method, path, body=None, token=None, expect=200):
    r = urllib.request.Request(BASE + path, method=method)
    r.add_header("Content-Type", "application/json")
    if token:
        r.add_header("Authorization", f"Bearer {token}")
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(r, data=data, timeout=15) as resp:
            code, payload = resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        code, payload = e.code, json.loads(e.read().decode() or "{}")
    if code != expect:
        failures.append(f"{method} {path} -> {code} (expected {expect}): {json.dumps(payload)[:200]}")
    return payload


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  {extra}" if extra else ""))
    if not cond:
        failures.append(name + " " + extra)


# public surface
h = req("GET", "/health")
check("health", h.get("ok") is True)

s = req("GET", "/stats")
check("stats", s["active_markets"] >= 10 and s["total_volume"] > 100000,
      f"active={s['active_markets']} vol={s['total_volume']}")

mk = req("GET", "/markets?limit=60")
check("markets list", len(mk["markets"]) >= 15, f"count={len(mk['markets'])}")
slug = mk["markets"][0]["slug"]
card = mk["markets"][0]
check("market card fields", all(k in card for k in ("yes_price", "no_price", "volume", "sparkline", "end_date")))

d = req("GET", f"/markets/{slug}")
check("market detail", d["slug"] == slug and "rules" in d and "description" in d)

b = req("GET", f"/markets/{slug}/book")
check("book", b["book"]["yes"]["asks"] and b["book"]["yes"]["bids"], f"yes asks={len(b['book']['yes']['asks'])} bids={len(b['book']['yes']['bids'])}")
check("book sums to 1", abs(b["yes_mid"] + b["no_mid"] - 1.0) < 0.02, f"mid={b['yes_mid']}")

hist = req("GET", f"/markets/{slug}/history?hours=720")
check("history", len(hist["points"]) > 100, f"points={len(hist['points'])}")

# auth
demo = req("POST", "/auth/demo-login")
tok = demo["token"]
check("demo login", demo["user"]["usdc_balance"] == 1000.0 and demo["user"]["wallet_address"].startswith("0x"))

import re as _re
uname = "tester_" + _re.sub(r"[^A-Za-z0-9_]", "x", demo["token"][:8])
reg = req("POST", "/auth/register", {"username": uname, "password": "secret123", "email": "t@t.io"})
check("register", reg["user"]["username"].startswith("tester_"))

me = req("GET", "/auth/me", token=tok)
check("auth me", me["usdc_balance"] == 1000.0)

bad = req("POST", "/auth/login", {"username": "nobody", "password": "wrong"}, expect=401)
check("bad login 401", True)

# trading: market buy
yes_price = d["yes_price"]
fill = req("POST", "/orders", {"slug": slug, "outcome": "yes", "side": "buy", "order_type": "market", "size": 100}, token=tok)
f = fill["fill"]
check("market buy fills", f["filled"] == 100 and f["avg_price"] > 0, f"avg={f['avg_price']} status={f['status']}")
check("balance debited", fill["balance"] < 1000.0, f"balance={fill['balance']}")

pf = req("GET", "/portfolio", token=tok)
pos = [p for p in pf["positions"] if p["market_slug"] == slug and p["outcome"] == "yes"]
check("position recorded", len(pos) == 1 and pos[0]["shares"] == 100, f"pnl={pos[0]['pnl'] if pos else 'n/a'}")

# sell it back
sell = req("POST", "/orders", {"slug": slug, "outcome": "yes", "side": "sell", "order_type": "market", "size": 50}, token=tok)
check("market sell fills", sell["fill"]["filled"] == 50, f"avg={sell['fill']['avg_price']}")

# limit order resting
rest = req("POST", "/orders", {"slug": slug, "outcome": "no", "side": "buy", "order_type": "limit", "size": 200, "price": 0.30}, token=tok)
check("limit may fill or rest", rest["fill"]["filled"] >= 0)

oo = req("GET", "/orders/open", token=tok)
check("open orders list", isinstance(oo["orders"], list))
if oo["orders"]:
    oid = oo["orders"][0]["id"]
    req("DELETE", f"/orders/{oid}", token=tok)
    oo2 = req("GET", "/orders/open", token=tok)
    check("cancel order", all(o["id"] != oid for o in oo2["orders"]))

# NO side complement sanity
no_fill = req("POST", "/orders", {"slug": slug, "outcome": "no", "side": "buy", "order_type": "market", "size": 40}, token=tok)
check("buy NO works", no_fill["fill"]["filled"] == 40, f"avg(no)={no_fill['fill']['avg_price']}")

# insufficient balance rejection
poor = req("POST", "/orders", {"slug": slug, "outcome": "yes", "side": "buy", "order_type": "market", "size": 99999999}, token=tok, expect=400)
check("insufficient balance 400", True)

# sell shares we don't have
noown = req("POST", "/orders", {"slug": slug, "outcome": "yes", "side": "sell", "order_type": "market", "size": 999999}, token=tok, expect=400)
check("oversell rejected 400", True)

# social
req("POST", f"/markets/{slug}/comments", {"body": "Testing the comment flow."}, token=tok)
cm = req("GET", f"/markets/{slug}/comments")
check("comments", any("Testing the comment flow" in c["body"] for c in cm["comments"]))

act = req("GET", "/activity?limit=20")
check("activity", len(act["trades"]) >= 10, f"trades={len(act['trades'])}")

lb = req("GET", "/leaderboard")
check("leaderboard", len(lb["leaderboard"]) >= 5 and lb["leaderboard"][0]["rank"] == 1)

rw = req("GET", "/rewards", token=tok)
check("rewards", len(rw["markets"]) >= 5 and isinstance(rw["my_positions"], list))

# liquidity
liq = req("POST", f"/markets/{slug}/liquidity", {"amount": 100}, token=tok)
check("add liquidity", liq["ok"] is True and liq["liquidity"] > 0)
rw2 = req("GET", "/rewards", token=tok)
check("LP position shows", any(p["market_slug"] == slug for p in rw2["my_positions"]))
claim = req("POST", f"/markets/{slug}/claim-rewards", token=tok)
check("claim rewards route", "claimed" in claim)

# redeem a resolved market
res = req("GET", "/markets?status=resolved")
rslug = res["markets"][0]["slug"]
buy_res = req("POST", "/orders", {"slug": rslug, "outcome": "no", "side": "buy", "order_type": "market", "size": 10}, token=tok, expect=400)
rd = req("POST", "/portfolio/redeem", {"slug": rslug}, token=tok)
check("redeem resolved market", "payout" in rd, f"payout={rd.get('payout')}")

# faucet
fc = req("POST", "/wallet/faucet", token=tok)
check("faucet", fc.get("added") == 1000)

# market creation
newm = req("POST", "/markets", {
    "question": "Will arcmarket reach 1000 traders in 2027?",
    "description": "Counts registered users on the platform.",
    "category": "Crypto", "end_days": 30, "resolution_source": "Platform stats",
}, token=tok)
check("create market", newm["market"]["slug"].startswith("will-arcmarket"), newm["market"]["slug"])
trade_new = req("POST", "/orders", {"slug": newm["market"]["slug"], "outcome": "yes", "side": "buy", "order_type": "market", "size": 25}, token=tok)
check("trade new market", trade_new["fill"]["filled"] == 25)

# admin resolve
adm = req("POST", "/auth/login", {"username": "admin", "password": "arcmarket2026"})
check("admin login", "token" in adm)
rs = req("POST", "/admin/resolve", {"slug": newm["market"]["slug"], "resolution": "yes"}, token=adm["token"])
check("admin resolve", rs.get("resolution") == "yes")
rd2 = req("POST", "/portfolio/redeem", {"slug": newm["market"]["slug"]}, token=tok)
check("redeem after admin resolve", rd2.get("payout", 0) >= 25 * trade_new["fill"]["avg_price"] - 0.5, f"payout={rd2.get('payout')}")

print()
if failures:
    print(f"{len(failures)} FAILURES:")
    for f in failures:
        print(" -", f)
    raise SystemExit(1)
print("ALL BACKEND TESTS PASSED")
