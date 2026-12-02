"""arcmarket — live market simulator.

A background daemon thread that keeps the platform alive:
- random-walks fair values (mean-reverting around a market anchor)
- bot traders execute flow against the engine ladder -> live trades,
  moving mids, appended price points
- markets past their end date auto-resolve (weighted by final price)
- occasional bot comments keep the activity feed fresh
"""
from __future__ import annotations

import random
import threading
import time
import traceback
from datetime import timedelta

from db import Comment, Market, Transaction, User, utcnow
import engine
from seed import BOT_COMMENTS

_rng = random.Random()


def _pick_bot_user(db):
    bots = db.query(User).filter(User.is_bot.is_(True)).all()
    return _rng.choice(bots) if bots else None


def _simulate_tick(db):
    now = utcnow()
    active = db.query(Market).filter(Market.status == "active").all()

    # 1. auto-resolve expired markets
    for m in active:
        if m.end_date.replace(tzinfo=None) <= now:
            resolution = "yes" if _rng.random() < max(m.yes_mid, 0.03) else "no"
            engine.resolve_market(db, m, resolution)
            db.add(Transaction(user_id=m.created_by_id or 1, type="note", amount=0.0,
                               market_id=m.id, meta=f"Market resolved: {resolution.upper()}"))

    # 2. bot flow on 1-3 random markets
    n = _rng.randint(1, 3)
    for m in _rng.sample(active, min(n, len(active))):
        if m.status != "active":
            continue
        bot = _pick_bot_user(db)
        if bot is None:
            continue
        # mean-reverting random walk of the mid itself (news flow)
        anchor = 0.5 + (hash(m.slug) % 30 - 15) / 100.0  # stable per-market anchor
        shock = _rng.gauss(0, 0.006)
        pull = 0.015 * (anchor - m.yes_mid)
        m.yes_mid = engine.clamp_price(round(m.yes_mid + shock + pull, 4))

        outcome = "yes" if _rng.random() < 0.5 else "no"
        # bots lean with the move
        side = "buy" if _rng.random() < (0.5 + (m.yes_mid - 0.5) * 0.2) else "sell"
        size = _rng.randint(30, 900) * (1 if m.liquidity > 15000 else 0.5)
        size = max(5, int(size))
        try:
            engine.execute_order(db, m, bot, outcome, side, size, limit_price=None)
        except ValueError:
            db.rollback()

    # 3. occasional bot comment
    if _rng.random() < 0.06 and active:
        m = _rng.choice(active)
        bot = _pick_bot_user(db)
        if bot:
            db.add(Comment(market_id=m.id, user_id=bot.id, body=_rng.choice(BOT_COMMENTS)))

    db.commit()


def start_simulator(app_state: dict) -> threading.Thread:
    def loop():
        # initial delay so the web server boots first
        time.sleep(4)
        i = 0
        while True:
            try:
                from db import SessionLocal
                db = SessionLocal()
                try:
                    _simulate_tick(db)
                finally:
                    db.close()
            except Exception:
                traceback.print_exc()
            time.sleep(4 if i % 12 else 6)
            i += 1

    t = threading.Thread(target=loop, name="arcmarket-sim", daemon=True)
    t.start()
    return t
