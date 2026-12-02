"""arcmarket — trading engine.

Model (mirrors Polymarket's mechanics, simplified for the sandbox):
- Two outcome books per binary market (YES / NO, prices sum to 1).
- Real user limit orders rest on the books (price-time priority).
- Complementary crossing: BUY YES can match a resting BUY NO (complete-set
  minting); SELL YES can match a resting SELL NO (merging) — the same
  mechanism Polymarket's operator uses. Filler gets price improvement 1 - q.
- A synthetic liquidity pool backstops every book (depth scales with
  market.liquidity) so market orders always clear, with slippage ladder.
- Taker flows move the mid (impact ~ q / liquidity).
- Zero trading fees.
"""
from __future__ import annotations

import math
from datetime import datetime

from sqlalchemy.orm import Session

from db import LiquidityPosition, Market, Order, Position, PricePoint, Trade, Transaction, User, utcnow

HALF_SPREAD = 0.01
TICK = 0.005
LEVELS = 8
LEVEL_W = [1.0, 0.8, 0.65, 0.5, 0.4, 0.3, 0.22, 0.16]
SIDE_CASH = 0.40  # fraction of market.liquidity backing each synthetic side
COMPLEMENT = {"yes": "no", "no": "yes"}
OPP = {"buy": "sell", "sell": "buy"}


def clamp_price(p: float) -> float:
    return max(0.01, min(0.99, p))


def no_mid(market: Market) -> float:
    return clamp_price(1.0 - market.yes_mid)


# ---------------------------------------------------------------- ladder ----


def ladder(market: Market, outcome: str) -> dict:
    """Synthetic depth for one outcome: {'asks': [(price, shares)], 'bids': [...]}."""
    m = market.yes_mid if outcome == "yes" else no_mid(market)
    total_w = sum(LEVEL_W)
    cash = max(market.liquidity, 500.0) * SIDE_CASH

    def side_prices(center: float, step_sign: float) -> list[float]:
        out = []
        for i in range(LEVELS):
            p = clamp_price(center + step_sign * (HALF_SPREAD + i * TICK))
            out.append(round(p, 4))
        return out

    asks = side_prices(m + HALF_SPREAD, +1)
    bids = side_prices(m - HALF_SPREAD, -1)
    ask_levels = []
    bid_levels = []
    for i in range(LEVELS):
        w = LEVEL_W[i] / total_w * cash
        ask_levels.append((asks[i], round(w / asks[i], 2)))
        bid_levels.append((bids[i], round(w / bids[i], 2)))
    return {"asks": ask_levels, "bids": bid_levels}


def best_exec_price(market: Market, outcome: str, side: str) -> float:
    lad = ladder(market, outcome)
    levels = lad["asks"] if side == "buy" else lad["bids"]
    return levels[0][0]


# ------------------------------------------------------------ real book -----


def real_book(db: Session, market: Market) -> dict:
    """Resting user orders grouped per outcome."""
    orders = (
        db.query(Order)
        .filter(Order.market_id == market.id, Order.status.in_(["open", "partial"]))
        .order_by(Order.created_at.asc())
        .all()
    )
    book = {"yes": {"buys": [], "sells": []}, "no": {"buys": [], "sells": []}}
    for o in orders:
        remaining = round(o.size - o.filled, 2)
        if remaining <= 0:
            continue
        book[o.outcome]["buys" if o.side == "buy" else "sells"].append(o)
    return book


def aggregate_book_view(db: Session, market: Market) -> dict:
    """Merged depth view (real orders + synthetic ladder) per outcome."""
    rb = real_book(db, market)
    out = {}
    for outcome in ("yes", "no"):
        lad = ladder(market, outcome)
        asks: dict[float, float] = {}
        bids: dict[float, float] = {}
        for price, shares in lad["asks"]:
            asks[price] = asks.get(price, 0.0) + shares
        for price, shares in lad["bids"]:
            bids[price] = bids.get(price, 0.0) + shares
        for o in rb[outcome]["sells"]:
            p = round(o.price, 4)
            asks[p] = asks.get(p, 0.0) + (o.size - o.filled)
        for o in rb[outcome]["buys"]:
            p = round(o.price, 4)
            bids[p] = bids.get(p, 0.0) + (o.size - o.filled)
        out[outcome] = {
            "asks": sorted([[p, round(s, 2)] for p, s in asks.items()]),
            "bids": sorted([[p, round(s, 2)] for p, s in bids.items()], reverse=True),
        }
    return out


# ------------------------------------------------------------ execution -----


class FillReport(dict):
    pass


def _apply_taker_buy(db: Session, taker: User, market: Market, outcome: str, shares: float, price: float):
    cost = round(price * shares, 4)
    if taker.usdc_balance + 1e-9 < cost:
        raise ValueError(f"Insufficient balance: need {cost:.2f} USDC, have {taker.usdc_balance:.2f}")
    taker.usdc_balance = round(taker.usdc_balance - cost, 4)
    pos = _get_position(db, taker.id, market.id, outcome)
    if pos is None:
        pos = Position(user_id=taker.id, market_id=market.id, outcome=outcome, shares=0.0, avg_price=0.0)
        db.add(pos)
    total_cost = pos.avg_price * pos.shares + cost
    pos.shares = round(pos.shares + shares, 4)
    pos.avg_price = round(total_cost / pos.shares, 4) if pos.shares > 0 else 0.0
    return cost


def _apply_taker_sell(db: Session, taker: User, market: Market, outcome: str, shares: float, price: float):
    pos = _get_position(db, taker.id, market.id, outcome)
    if pos is None or pos.shares + 1e-9 < shares:
        have = pos.shares if pos else 0.0
        raise ValueError(f"Insufficient {outcome.upper()} shares: need {shares}, have {have:.2f}")
    proceeds = round(price * shares, 4)
    taker.usdc_balance = round(taker.usdc_balance + proceeds, 4)
    pnl = round(shares * (price - pos.avg_price), 4)
    taker.realized_pnl = round(taker.realized_pnl + pnl, 4)
    pos.shares = round(pos.shares - shares, 4)
    if pos.shares <= 1e-6:
        pos.shares = 0.0
        pos.avg_price = 0.0
    return proceeds


def _apply_maker_fill(db: Session, order: Order, fill_shares: float, fill_price: float):
    """Settle a resting limit order (its owner's economics at ITS price)."""
    user = order.user
    price = order.price  # makers always fill at their own limit price
    if order.side == "buy":
        cost = round(price * fill_shares, 4)
        if user.usdc_balance + 1e-9 < cost:
            return 0.0  # maker broke; skip
        user.usdc_balance = round(user.usdc_balance - cost, 4)
        pos = _get_position(db, user.id, order.market_id, order.outcome)
        if pos is None:
            pos = Position(user_id=user.id, market_id=order.market_id, outcome=order.outcome,
                           shares=0.0, avg_price=0.0)
            db.add(pos)
        total_cost = pos.avg_price * pos.shares + cost
        pos.shares = round(pos.shares + fill_shares, 4)
        pos.avg_price = round(total_cost / pos.shares, 4) if pos.shares > 0 else 0.0
    else:
        pos = _get_position(db, user.id, order.market_id, order.outcome)
        if pos is None or pos.shares + 1e-9 < fill_shares:
            return 0.0
        proceeds = round(price * fill_shares, 4)
        user.usdc_balance = round(user.usdc_balance + proceeds, 4)
        user.realized_pnl = round(user.realized_pnl + fill_shares * (price - pos.avg_price), 4)
        pos.shares = round(pos.shares - fill_shares, 4)
        if pos.shares <= 1e-6:
            pos.shares = 0.0
            pos.avg_price = 0.0
    user.volume_traded = round(user.volume_traded + price * fill_shares, 4)
    order.filled = round(order.filled + fill_shares, 4)
    order.avg_fill = price
    order.status = "filled" if order.filled >= order.size - 1e-6 else "partial"
    return fill_shares


def _get_position(db: Session, user_id: int, market_id: int, outcome: str) -> Position | None:
    return (
        db.query(Position)
        .filter(Position.user_id == user_id, Position.market_id == market_id, Position.outcome == outcome)
        .first()
    )


def _record_trade(db: Session, market: Market, taker: User | None, maker: User | None,
                  outcome: str, side: str, price: float, shares: float, source: str):
    notional = round(price * shares, 4)
    db.add(Trade(market_id=market.id, taker_id=taker.id if taker else None,
                 maker_id=maker.id if maker else None, outcome=outcome, side=side,
                 price=price, shares=shares, notional=notional, source=source))
    market.volume = round(market.volume + notional, 4)


def _shift_mid(market: Market, outcome: str, taker_side: str, shares: float):
    """Taker flow pushes the outcome's price; complement mirrors to keep sum = 1."""
    impact = shares * 0.5 / (max(market.liquidity, 500.0) + 2000.0)
    delta = impact if taker_side == "buy" else -impact
    if outcome == "yes":
        market.yes_mid = clamp_price(round(market.yes_mid + delta, 4))
    else:
        market.yes_mid = clamp_price(round(market.yes_mid - delta, 4))


def execute_order(db: Session, market: Market, taker: User, outcome: str, side: str,
                  size: float, limit_price: float | None = None) -> FillReport:
    """Execute a taker order. Returns fill report dict."""
    if market.status != "active":
        raise ValueError("Market is not active for trading")
    if outcome not in ("yes", "no") or side not in ("buy", "sell"):
        raise ValueError("Invalid outcome or side")
    if size < 1:
        raise ValueError("Minimum order size is 1 share")
    if size > 500_000:
        raise ValueError("Maximum order size is 500,000 shares")

    cap = clamp_price(limit_price) if limit_price else None
    remaining = size
    fills = []  # (shares, price, maker_user|None, maker_order|None, kind)

    rb = real_book(db, market)

    # --- 1. same-outcome real book --------------------------------------
    opp_side = OPP[side]  # the maker side we consume
    same_book = rb[outcome]["buys"] if opp_side == "buy" else rb[outcome]["sells"]
    if side == "buy":
        same_book = sorted([o for o in same_book if (cap is None or o.price <= cap + 1e-9)],
                           key=lambda o: (o.price, o.created_at))
    else:
        same_book = sorted([o for o in same_book if (cap is None or o.price >= cap - 1e-9)],
                           key=lambda o: (-o.price, o.created_at))
    for maker_order in same_book:
        if maker_order.user_id == taker.id:
            continue  # no self-match
        if remaining <= 1e-9:
            break
        avail = round(maker_order.size - maker_order.filled, 4)
        take = min(avail, remaining)
        done = _apply_maker_fill(db, maker_order, take, maker_order.price)
        if done <= 0:
            continue
        fills.append((done, maker_order.price, maker_order.user, maker_order, "book"))
        remaining = round(remaining - done, 4)

    # --- 2. complementary real book (mint / merge) ----------------------
    comp = COMPLEMENT[outcome]
    if remaining > 1e-9:
        comp_orders = rb[comp]["buys"] if side == "buy" else rb[comp]["sells"]
        # BUY outcome p matches BUY comp at q >= 1 - p  (minting)
        # SELL outcome p matches SELL comp at q <= 1 - p  (merging)
        if side == "buy":
            comp_orders = sorted([o for o in comp_orders if (cap is None or 1 - o.price <= cap + 1e-9) and o.price >= 0.02],
                                 key=lambda o: (-o.price, o.created_at))
        else:
            comp_orders = sorted([o for o in comp_orders if (cap is None or 1 - o.price >= cap - 1e-9) and o.price <= 0.98],
                                 key=lambda o: (o.price, o.created_at))
        for maker_order in comp_orders:
            if maker_order.user_id == taker.id:
                continue
            if remaining <= 1e-9:
                break
            avail = round(maker_order.size - maker_order.filled, 4)
            take = min(avail, remaining)
            done = _apply_maker_fill(db, maker_order, take, maker_order.price)
            if done <= 0:
                continue
            fill_price = round(1 - maker_order.price, 4)  # price improvement for taker
            fills.append((done, fill_price, maker_order.user, maker_order, "mint" if side == "buy" else "merge"))
            remaining = round(remaining - done, 4)

    # --- 3. synthetic pool ladder (backstop) ----------------------------
    if remaining > 1e-9:
        lad = ladder(market, outcome)
        levels = lad["asks"] if side == "buy" else lad["bids"]
        for price, avail in levels:
            if remaining <= 1e-9:
                break
            if cap is not None:
                if side == "buy" and price > cap + 1e-9:
                    break
                if side == "sell" and price < cap - 1e-9:
                    break
            take = min(avail, remaining)
            fills.append((take, price, None, None, "pool"))
            remaining = round(remaining - take, 4)

    if not fills:
        if limit_price is not None:
            # does not cross anything -> rest on the book
            order = Order(user_id=taker.id, market_id=market.id, outcome=outcome, side=side,
                          otype="limit", price=clamp_price(limit_price), size=size,
                          filled=0.0, avg_fill=0.0, status="open")
            db.add(order)
            db.flush()
            return FillReport(
                filled=0.0, remaining=round(size, 4), avg_price=0.0, total=0.0,
                side=side, outcome=outcome, order_id=order.id, status="open", legs=[],
            )
        raise ValueError("No liquidity available to fill this market order")

    # --- settle taker ----------------------------------------------------
    taker_filled = 0.0
    taker_cost_or_proceeds = 0.0
    for shares_f, price_f, _, _, _ in fills:
        if side == "buy":
            taker_cost_or_proceeds += _apply_taker_buy(db, taker, market, outcome, shares_f, price_f)
        else:
            taker_cost_or_proceeds += _apply_taker_sell(db, taker, market, outcome, shares_f, price_f)
        taker_filled += shares_f
    taker_filled = round(taker_filled, 4)
    avg_price = round(taker_cost_or_proceeds / taker_filled, 4)

    taker.volume_traded = round(taker.volume_traded + taker_cost_or_proceeds, 4)

    # trade records + mid impact (only non-complementary legs move the mid)
    for shares_f, price_f, maker_u, maker_o, kind in fills:
        _record_trade(db, market, taker, maker_u, outcome, side, price_f, shares_f,
                      "bot" if taker.is_bot else "user")
        if kind in ("book", "pool"):
            _shift_mid(market, outcome, side, shares_f)

    # order record
    is_full = remaining <= 1e-9
    if limit_price is not None and not is_full:
        order = Order(user_id=taker.id, market_id=market.id, outcome=outcome, side=side,
                      otype="limit", price=clamp_price(limit_price), size=size,
                      filled=taker_filled, avg_fill=avg_price,
                      status="filled" if is_full else ("partial" if taker_filled > 0 else "open"))
        db.add(order)
        db.flush()
    else:
        order = Order(user_id=taker.id, market_id=market.id, outcome=outcome, side=side,
                      otype="market" if limit_price is None else "limit",
                      price=cap if cap else avg_price, size=size, filled=taker_filled,
                      avg_fill=avg_price, status="filled" if is_full else "cancelled")
        db.add(order)
        db.flush()

    db.add(PricePoint(market_id=market.id, price=market.yes_mid, ts=utcnow()))

    return FillReport(
        filled=taker_filled,
        remaining=round(remaining, 4),
        avg_price=avg_price,
        total=round(taker_cost_or_proceeds, 4),
        side=side,
        outcome=outcome,
        order_id=order.id,
        status=order.status,
        legs=[
            {"shares": round(s, 2), "price": p, "kind": k}
            for s, p, _, _, k in fills
        ],
    )


def cancel_order(db: Session, user: User, order_id: int) -> Order:
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    if not order:
        raise ValueError("Order not found")
    if order.status not in ("open", "partial"):
        raise ValueError("Order is not cancellable")
    order.status = "cancelled"
    return order


# ------------------------------------------------------------ liquidity -----


def add_liquidity(db: Session, user: User, market: Market, amount: float) -> LiquidityPosition:
    if market.status != "active":
        raise ValueError("Market is not active")
    if amount < 10:
        raise ValueError("Minimum liquidity deposit is 10 USDC")
    if user.usdc_balance < amount:
        raise ValueError("Insufficient balance")
    user.usdc_balance = round(user.usdc_balance - amount, 4)
    market.liquidity = round(market.liquidity + amount, 4)
    lp = (
        db.query(LiquidityPosition)
        .filter(LiquidityPosition.user_id == user.id, LiquidityPosition.market_id == market.id)
        .first()
    )
    if lp is None:
        lp = LiquidityPosition(user_id=user.id, market_id=market.id, lp_shares=0.0,
                               contributed=0.0, rewards_accrued=0.0, last_accrued_at=utcnow())
        db.add(lp)
    lp.lp_shares = round(lp.lp_shares + amount, 4)  # 1 USDC = 1 LP share
    lp.contributed = round(lp.contributed + amount, 4)
    market.lp_shares = round(market.lp_shares + amount, 4)
    db.add(Transaction(user_id=user.id, type="liq_add", amount=-amount, market_id=market.id,
                       meta=f"Added {amount:.2f} USDC liquidity"))
    return lp


def accrue_rewards(lp: LiquidityPosition, market: Market, now: datetime | None = None) -> float:
    """Lazy reward accrual since last_accrued_at."""
    now = now or utcnow()
    if market.lp_shares <= 0 or lp.lp_shares <= 0 or market.reward_rate <= 0:
        lp.last_accrued_at = now
        return 0.0
    elapsed_days = max((now - lp.last_accrued_at).total_seconds(), 0) / 86400.0
    share = min(lp.lp_shares / market.lp_shares, 1.0)
    earned = market.reward_rate * elapsed_days * share
    lp.rewards_accrued = round(lp.rewards_accrued + earned, 4)
    lp.last_accrued_at = now
    return lp.rewards_accrued


def claim_rewards(db: Session, user: User, market: Market) -> float:
    lp = (
        db.query(LiquidityPosition)
        .filter(LiquidityPosition.user_id == user.id, LiquidityPosition.market_id == market.id)
        .first()
    )
    if not lp or lp.rewards_accrued < 0.01:
        return 0.0
    accrue_rewards(lp, market)
    amount = lp.rewards_accrued
    user.usdc_balance = round(user.usdc_balance + amount, 4)
    lp.rewards_accrued = 0.0
    lp.last_accrued_at = utcnow()
    db.add(Transaction(user_id=user.id, type="reward", amount=amount, market_id=market.id,
                       meta=f"Liquidity rewards from '{market.question[:60]}'"))
    return round(amount, 4)


def remove_liquidity(db: Session, user: User, market: Market, shares: float) -> float:
    lp = (
        db.query(LiquidityPosition)
        .filter(LiquidityPosition.user_id == user.id, LiquidityPosition.market_id == market.id)
        .first()
    )
    if not lp or lp.lp_shares < shares - 1e-9 or shares <= 0:
        raise ValueError("Invalid LP shares to remove")
    accrue_rewards(lp, market)
    market.liquidity = round(max(market.liquidity - shares, 0.0), 4)
    market.lp_shares = round(max(market.lp_shares - shares, 0.0), 4)
    lp.lp_shares = round(lp.lp_shares - shares, 4)
    lp.contributed = round(max(lp.contributed - shares, 0.0), 4)
    user.usdc_balance = round(user.usdc_balance + shares, 4)
    db.add(Transaction(user_id=user.id, type="liq_remove", amount=shares, market_id=market.id,
                       meta=f"Removed {shares:.2f} USDC liquidity"))
    return shares


# ------------------------------------------------------------ resolution ----


def redeem_positions(db: Session, user: User, market: Market) -> float:
    """Pay out winning positions at $1.00 / share after resolution."""
    if market.status != "resolved":
        raise ValueError("Market is not resolved yet")
    positions = (
        db.query(Position)
        .filter(Position.user_id == user.id, Position.market_id == market.id, Position.shares > 1e-6)
        .all()
    )
    payout = 0.0
    for pos in positions:
        if market.resolution == "void":
            amount = round(pos.shares * pos.avg_price, 4)
        elif pos.outcome == market.resolution:
            amount = round(pos.shares * 1.0, 4)
        else:
            amount = 0.0
        if amount > 0:
            user.usdc_balance = round(user.usdc_balance + amount, 4)
            pnl = round(pos.shares * (1.0 if pos.outcome == market.resolution else 0.0) - pos.shares * pos.avg_price, 4)
            user.realized_pnl = round(user.realized_pnl + pnl, 4)
            payout += amount
        db.add(Transaction(user_id=user.id, type="redeem",
                           amount=amount if amount > 0 else 0.0, market_id=market.id,
                           meta=f"Redeemed {pos.shares:.2f} {pos.outcome.upper()} shares"))
        pos.shares = 0.0
        pos.avg_price = 0.0
    return round(payout, 4)


def resolve_market(db: Session, market: Market, resolution: str) -> Market:
    if market.status == "resolved":
        raise ValueError("Market already resolved")
    if resolution not in ("yes", "no", "void"):
        raise ValueError("Invalid resolution")
    market.status = "resolved"
    market.resolution = resolution
    market.yes_mid = 1.0 if resolution == "yes" else 0.0 if resolution == "no" else market.yes_mid
    db.add(PricePoint(market_id=market.id, price=market.yes_mid, ts=utcnow()))
    # cancel all open orders on this market
    db.query(Order).filter(Order.market_id == market.id, Order.status.in_(["open", "partial"])) \
        .update({"status": "cancelled"}, synchronize_session=False)
    return market


def position_value(pos: Position, market: Market) -> float:
    if market.status == "resolved":
        p = 1.0 if (market.resolution == pos.outcome and market.resolution != "void") else 0.0
        return round(pos.shares * p, 4)
    m = market.yes_mid if pos.outcome == "yes" else no_mid(market)
    return round(pos.shares * m, 4)


def unrealized_pnl(pos: Position, market: Market) -> float:
    return round(position_value(pos, market) - pos.shares * pos.avg_price, 4)
