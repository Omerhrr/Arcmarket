"""arcmarket — seed data: markets, bot traders, price history, activity."""
from __future__ import annotations

import random
from datetime import timedelta

from db import Comment, LiquidityPosition, Market, Position, PricePoint, Trade, Transaction, User, utcnow
from security import gen_wallet_address, hash_password

_rng = random.Random(42)

CATEGORIES = ["Politics", "Crypto", "Sports", "AI & Tech", "Culture", "Economics"]

# (slug, question, category, icon_ticker, color, days_to_end, open_price, yes_mid,
#  liquidity, volume, reward_rate, featured, description, rules, source)
ACTIVE_MARKETS = [
    ("btc-150k-march-2027", "Will Bitcoin hit $150,000 by March 31, 2027?", "Crypto", "BTC", "#f7931a",
     119, 0.42, 0.48, 32000, 890000, 320, True,
     "This market resolves YES if Bitcoin's price on any major exchange reaches or exceeds $150,000 at any point before March 31, 2027, 23:59 UTC.",
     "Resolves YES if BTC/USD trades at or above $150,000 on at least one of Coinbase, Binance, or Kraken before the end date. Otherwise NO.",
     "CoinGecko"),
    ("eth-8k-q1-2027", "Will Ethereum trade above $8,000 in Q1 2027?", "Crypto", "ETH", "#627eea",
     120, 0.24, 0.29, 18000, 410000, 180, False,
     "Resolves YES if ETH/USD exceeds $8,000 at any time between January 1 and March 31, 2027.",
     "The official closing or intraday high price on CoinGecko in USD will be used. Must exceed $8,000.00 at least once during the window.",
     "CoinGecko"),
    ("arc-tvl-5b-june-2027", "Will Arc blockchain TVL exceed $5B by June 30, 2027?", "Crypto", "ARC", "#14b8a6",
     210, 0.35, 0.57, 26000, 520000, 260, True,
     "This market tracks total value locked on the Arc blockchain. Resolves YES if public dashboards report TVL above $5 billion before the end of June 2027.",
     "TVL as reported by DefiLlama for the Arc network. If Arc is not separately tracked, aggregate dashboard figures will be used.",
     "DefiLlama"),
    ("fed-cut-50bps-jan-2027", "Will the Fed cut rates by 50bps at the January 2027 FOMC?", "Economics", "FED", "#e11d48",
     58, 0.30, 0.22, 21000, 640000, 210, False,
     "Resolves YES if the Federal Open Market Committee reduces the federal funds target range by at least 50 basis points at its January 2027 meeting.",
     "The decision announced at the conclusion of the January 26-27, 2027 FOMC meeting is final. A 25bps cut or a hold resolves NO.",
     "Federal Reserve"),
    ("us-cpi-below-2-apr-2027", "Will US CPI inflation fall below 2.0% by April 2027?", "Economics", "CPI", "#0ea5e9",
     150, 0.28, 0.33, 14000, 280000, 140, False,
     "Resolves YES if the year-over-year headline CPI reading for any month through April 2027 comes in below 2.0%.",
     "Uses the BLS Consumer Price Index for All Urban Consumers (CPI-U), seasonally unadjusted, released in the standard monthly report.",
     "U.S. Bureau of Labor Statistics"),
    ("gov-shutdown-before-march-2027", "Will the US government shut down before March 2027?", "Politics", "USG", "#dc2626",
     115, 0.26, 0.31, 19000, 470000, 190, False,
     "Resolves YES if a lapse in appropriations causes a federal government shutdown lasting at least one full calendar day before March 31, 2027.",
     "A shutdown is defined as a funding gap that halts regular operations of federal agencies. Weekend-only funding gaps do not count.",
     "Major news consensus"),
    ("nato-new-member-july-2027", "Will any new country join NATO before July 2027?", "Politics", "NATO", "#2563eb",
     210, 0.34, 0.27, 12000, 190000, 130, False,
     "Resolves YES if any country formally becomes a NATO member state, completing accession, before July 1, 2027.",
     "Accession must be complete with deposit of instruments of accession. Signature of protocols alone does not count.",
     "NATO official announcements"),
    ("broncos-super-bowl-lxi", "Will the Denver Broncos win Super Bowl LXI?", "Sports", "DEN", "#fb923c",
     70, 0.11, 0.15, 16000, 390000, 170, True,
     "Resolves YES if the Denver Broncos win Super Bowl LXI, scheduled for February 2027.",
     "The official result as declared by the NFL at the conclusion of the game counts. Forfeits or changed dates still count toward resolution.",
     "NFL"),
    ("real-madrid-ucl-2027", "Will Real Madrid win the 2026-27 Champions League?", "Sports", "RMA", "#a3a3a3",
     190, 0.14, 0.17, 13000, 240000, 150, False,
     "Resolves YES if Real Madrid CF wins the final of the 2026-27 UEFA Champions League.",
     "Official UEFA result only. If the final is abandoned and not replayed, the market voids.",
     "UEFA"),
    ("india-cricket-worldcup-2027", "Will India win the 2027 Cricket World Cup?", "Sports", "IND", "#22c55e",
     130, 0.31, 0.38, 11000, 160000, 120, False,
     "Resolves YES if India wins the final of the 2027 ICC Cricket World Cup.",
     "Official ICC result. Rain-affected outcomes decided by official tournament rules count.",
     "ICC"),
    ("gpt6-by-june-2027", "Will OpenAI release GPT-6 by June 30, 2027?", "AI & Tech", "GPT", "#8b5cf6",
     210, 0.46, 0.52, 28000, 760000, 300, True,
     "Resolves YES if OpenAI publicly releases or announces general availability of a model branded GPT-6 (or o6-successor marketed as the GPT-6 generation) before July 1, 2027.",
     "General availability counts; a paid API launch or consumer product launch both qualify. Rumors and leaked benchmarks do not.",
     "OpenAI announcements"),
    ("claude-6-by-april-2027", "Will Anthropic release Claude 6 by April 30, 2027?", "AI & Tech", "CLD", "#d97706",
     150, 0.38, 0.44, 17000, 330000, 170, False,
     "Resolves YES if Anthropic publicly releases Claude 6 (any variant, e.g. Opus/Sonnet 6) before May 1, 2027.",
     "Public availability, not announcement, is required. Point releases of Claude 4.x do not count.",
     "Anthropic announcements"),
    ("apple-foldable-sept-2027", "Will Apple announce a foldable iPhone before September 2027?", "AI & Tech", "AAPL", "#64748b",
     270, 0.63, 0.71, 20000, 420000, 200, False,
     "Resolves YES if Apple holds an event or issues a press release announcing a foldable iPhone model before September 1, 2027.",
     "Announcement is sufficient; shipping is not required. An announcement of a concept or patent does not count.",
     "Apple events / major news"),
    ("starship-20-launches-2027", "Will SpaceX complete 20 Starship launches in 2027?", "AI & Tech", "SPCX", "#334155",
     395, 0.29, 0.24, 15000, 210000, 150, False,
     "Resolves YES if SpaceX completes at least 20 Starship orbital test or operational launch attempts during calendar year 2027.",
     "A launch counts once the vehicle clears the pad. Suborbital hops and static fires do not count.",
     "SpaceX / FAA records"),
    ("taylor-tour-2027", "Will Taylor Swift announce a new world tour in 2027?", "Culture", "TS", "#ec4899",
     300, 0.41, 0.49, 9000, 140000, 100, False,
     "Resolves YES if Taylor Swift or her team officially announces a headlining world tour with dates in 2027 or later.",
     "Announcement via official channels (social media, press release, tour website) counts. Reunion-style one-off shows do not.",
     "Artist official channels"),
    ("gta6-goty-2027", "Will GTA 6 win Game of the Year at The Game Awards 2027?", "Culture", "GTA", "#eab308",
     350, 0.35, 0.62, 10000, 175000, 110, False,
     "Resolves YES if Grand Theft Auto 6 wins the Game of the Year award at The Game Awards ceremony in December 2027.",
     "The award presented during the official ceremony is definitive. Renaming of the award voids the market.",
     "The Game Awards"),
]

# (slug, question, category, ticker, color, end_date_offset_days_ago, resolution, open_price, final_walk_from)
RESOLVED_MARKETS = [
    ("btc-close-100k-nov-2026", "Will Bitcoin close above $100,000 on November 30, 2026?", "Crypto", "BTC",
     "#f7931a", 2, "yes", 0.67, 0.88),
    ("fed-cut-november-2026", "Did the Fed cut rates at the November 2026 FOMC meeting?", "Economics", "FED",
     "#e11d48", 20, "yes", 0.55, 0.93),
    ("messi-plays-worldcup-2026", "Did Lionel Messi play in the 2026 FIFA World Cup?", "Sports", "ARG",
     "#22c55e", 130, "yes", 0.72, 0.97),
    ("gpt6-by-dec-2026", "Will OpenAI release GPT-6 by December 1, 2026?", "AI & Tech", "GPT",
     "#8b5cf6", 1, "no", 0.49, 0.12),
]

BOT_USERS = [
    ("QuantQueen", 48250, 214500, 9840),
    ("CryptoWhale", 91200, 502300, 21430),
    ("PunditPat", 15600, 87400, 3120),
    ("SharkAttack", 64800, 301800, 15640),
    ("OddsMaker", 33200, 189600, 7210),
    ("DegenerateDan", 2100, 96500, -4830),
    ("FOMOFred", 4300, 71800, -2140),
    ("SteadyEddy", 22100, 64200, 4460),
    ("InsiderIvy", 55700, 248900, 12930),
    ("MoonMage", 8900, 55300, 1890),
]

BOT_COMMENTS = [
    "This is free money at these odds, honestly.",
    "Volume tells the whole story here. Smart money is loading up.",
    "I have been watching this market for weeks and the trend is clear.",
    "Everyone is sleeping on NO. That is the value side right now.",
    "The whale wallets are accumulating. Follow the flow.",
    "I trimmed my position after that last spike, will re-enter on a dip.",
    "Resolution criteria favor YES if you actually read them carefully.",
    "This reminds me of the 2025 markets that paid out huge on NO.",
    "Whatever happens, do not chase. Set your limit and wait.",
    "Liquidity is thin today, expect slippage if you market sell.",
    "Adding more liquidity here. The spread capture alone is worth it.",
    "Chart is coiling. Breakout above 60c and this goes fast.",
    "Hedged my exposure with the other market in this category.",
    "Long time holder, still not selling a single share.",
    "New here - why is the spread so wide on this one?",
    "Source data drops Friday, expect volatility before then.",
    "The polling average has been moving our direction all month.",
    "Buy the rumor, sell the resolution. Classic.",
    "I give this a 70% chance based on my own model. Market is wrong.",
    "Careful with limit orders near the end date, resolution risk is real.",
]

DESCRIPTION_EXTRA = (
    "Trading on arcmarket is simulated against the order book with USDC on Arc testnet. "
    "Shares redeem for $1.00 each if your side wins at resolution."
)


def seed_if_empty() -> bool:
    from db import SessionLocal
    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            return False
        _seed(db)
        db.commit()
        return True
    finally:
        db.close()


def _seed(db) -> None:
    now = utcnow()

    # ---- users -----------------------------------------------------------
    admin = User(username="admin", email="admin@arcmarket.io",
                 password_hash=hash_password("arcmarket2026"),
                 wallet_address=gen_wallet_address(), usdc_balance=100000.0,
                 is_admin=True, is_bot=False, volume_traded=0.0, realized_pnl=0.0)
    db.add(admin)
    db.flush()

    bots = []
    for name, bal, vol, pnl in BOT_USERS:
        u = User(username=name, email=f"{name.lower()}@arc.bot",
                 password_hash=hash_password("bot-no-login"),
                 wallet_address=gen_wallet_address(), usdc_balance=bal,
                 is_admin=False, is_bot=True, volume_traded=vol, realized_pnl=pnl,
                 created_at=now - timedelta(days=_rng.randint(60, 300)))
        db.add(u)
        bots.append(u)
    db.flush()

    # ---- markets ---------------------------------------------------------
    markets = []
    for (slug, question, category, ticker, color, days, open_p, mid, liq, vol, rr,
         featured, description, rules, source) in ACTIVE_MARKETS:
        m = Market(
            slug=slug, question=question, description=description, rules=rules,
            resolution_source=source, category=category, icon=ticker, color=color,
            end_date=now + timedelta(days=days), status="active", featured=featured,
            yes_mid=mid, open_price=open_p, volume=vol, liquidity=liq,
            reward_rate=rr, created_by_id=admin.id,
            created_at=now - timedelta(days=_rng.randint(20, 60)),
        )
        db.add(m)
        markets.append(m)
    db.flush()

    resolved_markets = []
    for (slug, question, category, ticker, color, days_ago, resolution, open_p, walk_from) in RESOLVED_MARKETS:
        m = Market(
            slug=slug, question=question,
            description=f"This market has resolved. Final outcome: {resolution.upper()}. " + DESCRIPTION_EXTRA,
            rules="See resolution source for the definitive criteria used.",
            resolution_source="Historical record", category=category, icon=ticker, color=color,
            end_date=now - timedelta(days=days_ago), status="resolved", resolution=resolution,
            featured=False, yes_mid=(1.0 if resolution == "yes" else 0.0),
            open_price=open_p, volume=_rng.randint(120000, 700000),
            liquidity=8000, reward_rate=80, created_by_id=admin.id,
            created_at=now - timedelta(days=days_ago + 40),
        )
        db.add(m)
        resolved_markets.append(m)
    db.flush()

    # ---- price history (hourly, 30 days) ---------------------------------
    def walk(m, target, start_price, hours):
        pts = []
        p = start_price
        for h in range(hours):
            drift = (target - p) * (1.0 / max(hours - h, 12))
            p = max(0.02, min(0.98, p + drift + _rng.gauss(0, 0.008)))
            pts.append(round(p, 4))
        pts[-1] = round(target, 4)
        return pts

    all_trades = []
    for m in markets:
        series = walk(m, m.yes_mid, m.open_price, 24 * 30)
        t0 = now - timedelta(days=30)
        rows = []
        for h, price in enumerate(series):
            rows.append(PricePoint(market_id=m.id, price=price,
                                   ts=t0 + timedelta(hours=h)))
        db.add_all(rows)
        # seeded trades over past 6 days along the series
        n_trades = _rng.randint(10, 16)
        for _ in range(n_trades):
            d = _rng.randint(0, 24 * 6)  # hours ago
            idx = max(0, min(len(series) - 1 - (24 * 6 - d), len(series) - 1))
            price = series[idx]
            bot = _rng.choice(bots)
            outcome = "yes" if _rng.random() < 0.55 else "no"
            side = "buy" if _rng.random() < 0.6 else "sell"
            shares = _rng.choice([50, 100, 200, 300, 500, 750, 1200])
            all_trades.append(Trade(
                market_id=m.id, taker_id=bot.id, maker_id=None, outcome=outcome,
                side=side, price=round(price if outcome == "yes" else 1 - price, 4),
                shares=shares, notional=round(price * shares, 2), source="bot",
                created_at=now - timedelta(days=6) + timedelta(hours=d),
            ))
        # bot positions
        holders = _rng.sample(bots, _rng.randint(2, 4))
        for bot in holders:
            outcome = "yes" if _rng.random() < 0.5 else "no"
            mprice = m.yes_mid if outcome == "yes" else 1 - m.yes_mid
            shares = _rng.choice([100, 200, 400, 800, 1500, 2500])
            db.add(Position(user_id=bot.id, market_id=m.id, outcome=outcome,
                            shares=shares,
                            avg_price=round(max(0.02, min(0.98, mprice + _rng.gauss(0, 0.05))), 4),
                            created_at=now - timedelta(days=_rng.randint(2, 25))))

    for m in resolved_markets:
        target = 1.0 if m.resolution == "yes" else 0.0
        series = walk(m, m.open_price + (target - m.open_price) * 0.6, m.open_price, 24 * 20)
        series += walk(m, target, series[-1], 24 * 10)
        t0 = m.created_at
        hours = len(series)
        for h, price in enumerate(series):
            db.add(PricePoint(market_id=m.id, price=price,
                              ts=t0 + timedelta(hours=h * (30 * 24) / hours)))
        db.add(PricePoint(market_id=m.id, price=target, ts=m.end_date))
        for _ in range(_rng.randint(8, 12)):
            bot = _rng.choice(bots)
            outcome = "yes" if _rng.random() < (0.7 if target > 0.5 else 0.3) else "no"
            shares = _rng.choice([100, 300, 500, 1000, 2000])
            all_trades.append(Trade(
                market_id=m.id, taker_id=bot.id, maker_id=None, outcome=outcome,
                side="buy", price=round(m.open_price if outcome == "yes" else 1 - m.open_price, 4),
                shares=shares, notional=round(m.open_price * shares, 2), source="bot",
                created_at=t0 + timedelta(days=_rng.randint(1, 30)),
            ))

    db.add_all(all_trades)

    # ---- LP seed (so rewards pages look alive) ---------------------------
    for m in _rng.sample(markets, 6):
        lp_user = _rng.choice(bots)
        amount = _rng.choice([1000, 2500, 5000])
        db.add(LiquidityPosition(user_id=lp_user.id, market_id=m.id, lp_shares=amount,
                                 contributed=amount, rewards_accrued=round(_rng.uniform(5, 60), 2),
                                 last_accrued_at=now - timedelta(hours=_rng.randint(1, 20)),
                                 created_at=now - timedelta(days=_rng.randint(3, 30))))

    # ---- comments --------------------------------------------------------
    for m in markets:
        for _ in range(_rng.randint(1, 3)):
            bot = _rng.choice(bots)
            db.add(Comment(market_id=m.id, user_id=bot.id,
                           body=_rng.choice(BOT_COMMENTS),
                           created_at=now - timedelta(hours=_rng.randint(1, 200))))
