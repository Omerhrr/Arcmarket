"""arcmarket — FastAPI application: all API routes."""
from __future__ import annotations

import math
import re
import secrets
from collections import defaultdict
from datetime import timedelta
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from db import (
    Comment,
    LiquidityPosition,
    Market,
    Order,
    Position,
    PricePoint,
    Trade,
    Transaction,
    User,
    get_db,
    init_db,
    utcnow,
)
import engine
import seed
from security import gen_wallet_address, hash_password, issue_token, verify_password, verify_token

CATEGORIES = ["Politics", "Crypto", "Sports", "AI & Tech", "Culture", "Economics"]

app = FastAPI(title="arcmarket API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()
    created = seed.seed_if_empty()
    print(f"[arcmarket] database ready, seeded={created}", flush=True)
    import sim
    sim.start_simulator({})


# ------------------------------------------------------------ auth utils ---


def get_current_user(request: Request, db: Session = Depends(get_db)) -> Optional[User]:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    uid = verify_token(auth[7:])
    if uid is None:
        return None
    return db.query(User).filter(User.id == uid).first()


def require_user(user: Optional[User]) -> User:
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in required")
    return user


# ------------------------------------------------------------ serializers --


def r2(x: float) -> float:
    return round(float(x), 2)


def r4(x: float) -> float:
    return round(float(x), 4)


def price_24h_ago(db: Session, market_id: int, current: float) -> float:
    cutoff = utcnow() - timedelta(hours=24)
    pt = (
        db.query(PricePoint)
        .filter(PricePoint.market_id == market_id, PricePoint.ts <= cutoff)
        .order_by(PricePoint.ts.desc())
        .first()
    )
    return r4(pt.price) if pt else r4(current)


def sparkline(db: Session, market_id: int, hours: int = 24, max_pts: int = 32) -> list:
    cutoff = utcnow() - timedelta(hours=hours)
    pts = (
        db.query(PricePoint)
        .filter(PricePoint.market_id == market_id, PricePoint.ts >= cutoff)
        .order_by(PricePoint.ts.asc())
        .all()
    )
    if len(pts) > max_pts:
        step = math.ceil(len(pts) / max_pts)
        pts = pts[::step]
    return [[int(p.ts.timestamp() * 1000), r4(p.price)] for p in pts]


def market_card(db: Session, m: Market) -> dict:
    chg = price_24h_ago(db, m.id, m.yes_mid)
    return {
        "id": m.id,
        "slug": m.slug,
        "question": m.question,
        "category": m.category,
        "icon": m.icon,
        "color": m.color,
        "status": m.status,
        "resolution": m.resolution,
        "featured": m.featured,
        "yes_price": r4(m.yes_mid) if m.status == "active" else (1.0 if m.resolution == "yes" else 0.0),
        "no_price": r4(engine.no_mid(m)) if m.status == "active" else (1.0 if m.resolution == "no" else 0.0),
        "change_24h": r4(m.yes_mid - chg) if m.status == "active" else 0.0,
        "volume": r2(m.volume),
        "liquidity": r2(m.liquidity),
        "end_date": m.end_date.isoformat() + "Z",
        "created_at": m.created_at.isoformat() + "Z",
        "sparkline": sparkline(db, m.id),
    }


def market_detail(db: Session, m: Market, user: Optional[User]) -> dict:
    card = market_card(db, m)
    card.update(
        {
            "description": m.description,
            "rules": m.rules,
            "resolution_source": m.resolution_source,
            "reward_rate": r2(m.reward_rate),
            "lp_shares": r2(m.lp_shares),
            "comments_count": db.query(Comment).filter(Comment.market_id == m.id).count(),
            "trades_count": db.query(Trade).filter(Trade.market_id == m.id).count(),
        }
    )
    if m.created_by:
        card["created_by"] = m.created_by.username
    if user:
        pos = (
            db.query(Position)
            .filter(Position.user_id == user.id, Position.market_id == m.id, Position.shares > 1e-6)
            .all()
        )
        card["my_positions"] = [
            {
                "outcome": p.outcome,
                "shares": r2(p.shares),
                "avg_price": r4(p.avg_price),
                "current_price": r4(m.yes_mid if p.outcome == "yes" else engine.no_mid(m)),
                "value": engine.position_value(p, m),
                "pnl": engine.unrealized_pnl(p, m),
            }
            for p in pos
        ]
        card["my_liquidity"] = next(
            (
                {
                    "lp_shares": r2(lp.lp_shares),
                    "rewards_accrued": r2(engine.accrue_rewards(lp, m)),
                }
                for lp in db.query(LiquidityPosition)
                .filter(LiquidityPosition.user_id == user.id, LiquidityPosition.market_id == m.id)
                .all()
            ),
            None,
        )
    else:
        card["my_positions"] = []
    return card


def user_public(u: User) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "wallet_address": u.wallet_address,
        "is_admin": u.is_admin,
        "created_at": u.created_at.isoformat() + "Z",
    }


def me_payload(u: User) -> dict:
    d = user_public(u)
    d["usdc_balance"] = r2(u.usdc_balance)
    return d


# ------------------------------------------------------------ schemas ------


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=6, max_length=100)
    email: str = Field(default="", max_length=120)


class LoginIn(BaseModel):
    username: str
    password: str


class OrderIn(BaseModel):
    slug: str
    outcome: str  # yes | no
    side: str  # buy | sell
    order_type: str = "market"  # market | limit
    size: float = Field(gt=0)
    price: Optional[float] = None  # limit price


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=800)


class MarketCreateIn(BaseModel):
    question: str = Field(min_length=12, max_length=240)
    description: str = Field(default="", max_length=2000)
    rules: str = Field(default="", max_length=2000)
    category: str
    end_days: int = Field(gt=0, le=365)
    resolution_source: str = Field(default="", max_length=200)
    add_liquidity: float = Field(default=0, ge=0)


class LiquidityIn(BaseModel):
    amount: float = Field(gt=0)


class LiquidityRemoveIn(BaseModel):
    shares: float = Field(gt=0)


class ResolveIn(BaseModel):
    slug: str
    resolution: str  # yes | no | void


class RedeemIn(BaseModel):
    slug: str


# ------------------------------------------------------------ auth routes --


@app.get("/api/health")
def health():
    return {"ok": True, "service": "arcmarket", "time": utcnow().isoformat() + "Z"}


@app.post("/api/auth/register")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if not re.fullmatch(r"[A-Za-z0-9_]+", data.username):
        raise HTTPException(400, "Username can only contain letters, numbers and underscores")
    if db.query(User).filter(User.username.ilike(data.username)).first():
        raise HTTPException(400, "Username already taken")
    u = User(
        username=data.username,
        email=data.email,
        password_hash=hash_password(data.password),
        wallet_address=gen_wallet_address(),
        usdc_balance=1000.0,
    )
    db.add(u)
    db.flush()
    db.add(Transaction(user_id=u.id, type="signup_bonus", amount=1000.0,
                       meta="Welcome bonus - funded via Arc testnet faucet"))
    db.commit()
    return {"token": issue_token(u.id), "user": me_payload(u)}


@app.post("/api/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    u = db.query(User).filter(User.username.ilike(data.username)).first()
    if not u or u.is_bot or not verify_password(data.password, u.password_hash):
        raise HTTPException(401, "Invalid username or password")
    return {"token": issue_token(u.id), "user": me_payload(u)}


@app.post("/api/auth/demo-login")
def demo_login(db: Session = Depends(get_db)):
    suffix = secrets.token_hex(3)
    u = User(
        username=f"trader_{suffix}",
        password_hash=hash_password(secrets.token_hex(16)),
        wallet_address=gen_wallet_address(),
        usdc_balance=1000.0,
    )
    db.add(u)
    db.flush()
    db.add(Transaction(user_id=u.id, type="signup_bonus", amount=1000.0,
                       meta="Demo account - funded via Arc testnet faucet"))
    db.commit()
    return {"token": issue_token(u.id), "user": me_payload(u)}


@app.get("/api/auth/me")
def me(user: Optional[User] = Depends(get_current_user), db: Session = Depends(get_db)):
    return me_payload(require_user(user))


# ------------------------------------------------------------ markets -----


@app.get("/api/markets")
def list_markets(
    category: Optional[str] = None,
    search: Optional[str] = None,
    status: str = "active",
    sort: str = "trending",
    featured: Optional[bool] = None,
    limit: int = 60,
    db: Session = Depends(get_db),
):
    q = db.query(Market)
    if status != "all":
        q = q.filter(Market.status == status)
    if category and category in CATEGORIES:
        q = q.filter(Market.category == category)
    if featured is not None:
        q = q.filter(Market.featured.is_(featured))
    if search:
        like = f"%{search}%"
        q = q.filter(Market.question.ilike(like))
    if sort == "ending":
        q = q.order_by(Market.end_date.asc())
    elif sort == "newest":
        q = q.order_by(Market.created_at.desc())
    elif sort == "liquidity":
        q = q.order_by(Market.liquidity.desc())
    else:  # trending
        q = q.order_by(Market.volume.desc())
    markets = q.limit(max(1, min(limit, 100))).all()
    return {"markets": [market_card(db, m) for m in markets]}


@app.get("/api/markets/{slug}")
def get_market(slug: str, user: Optional[User] = Depends(get_current_user), db: Session = Depends(get_db)):
    m = db.query(Market).filter(Market.slug == slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    return market_detail(db, m, user)


@app.get("/api/markets/{slug}/history")
def market_history(slug: str, hours: int = 168, db: Session = Depends(get_db)):
    m = db.query(Market).filter(Market.slug == slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    hours = max(1, min(hours, 24 * 60))
    cutoff = utcnow() - timedelta(hours=hours)
    pts = (
        db.query(PricePoint)
        .filter(PricePoint.market_id == m.id, PricePoint.ts >= cutoff)
        .order_by(PricePoint.ts.asc())
        .all()
    )
    step = math.ceil(len(pts) / 300) if len(pts) > 300 else 1
    pts = pts[::step]
    return {
        "points": [[int(p.ts.timestamp() * 1000), r4(p.price)] for p in pts],
        "current": r4(m.yes_mid),
    }


@app.get("/api/markets/{slug}/book")
def market_book(slug: str, db: Session = Depends(get_db)):
    m = db.query(Market).filter(Market.slug == slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    return {
        "slug": m.slug,
        "yes_mid": r4(m.yes_mid),
        "no_mid": r4(engine.no_mid(m)),
        "spread": 0.02,
        "book": engine.aggregate_book_view(db, m),
    }


@app.get("/api/markets/{slug}/trades")
def market_trades(slug: str, limit: int = 25, db: Session = Depends(get_db)):
    m = db.query(Market).filter(Market.slug == slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    trades = (
        db.query(Trade)
        .filter(Trade.market_id == m.id)
        .order_by(Trade.created_at.desc())
        .limit(min(limit, 100))
        .all()
    )
    return {"trades": [trade_row(t) for t in trades]}


def trade_row(t: Trade) -> dict:
    return {
        "id": t.id,
        "market_slug": t.market.slug,
        "market_question": t.market.question,
        "outcome": t.outcome,
        "side": t.side,
        "price": r4(t.price),
        "shares": r2(t.shares),
        "notional": r2(t.notional),
        "source": t.source,
        "taker": t.taker.username if t.taker else "Anonymous",
        "created_at": t.created_at.isoformat() + "Z",
    }


@app.post("/api/markets")
def create_market(data: MarketCreateIn, user: Optional[User] = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    u = require_user(user)
    if data.category not in CATEGORIES:
        raise HTTPException(400, f"Category must be one of: {', '.join(CATEGORIES)}")
    base = re.sub(r"[^a-z0-9]+", "-", data.question.lower()).strip("-")[:80] or "market"
    slug = base
    n = 1
    while db.query(Market).filter(Market.slug == slug).first():
        n += 1
        slug = f"{base}-{n}"
    m = Market(
        slug=slug,
        question=data.question.strip(),
        description=data.description.strip() or "No description provided.",
        rules=data.rules.strip() or "Resolves according to publicly verifiable sources referenced in the description.",
        resolution_source=data.resolution_source.strip() or "Public consensus sources",
        category=data.category,
        icon=data.category[:3].upper(),
        color="#14b8a6",
        end_date=utcnow() + timedelta(days=data.end_days),
        status="active",
        yes_mid=0.5,
        open_price=0.5,
        volume=0.0,
        liquidity=2000.0,
        lp_shares=0.0,
        reward_rate=100.0,
        created_by_id=u.id,
    )
    db.add(m)
    db.flush()
    if data.add_liquidity > 0:
        try:
            engine.add_liquidity(db, u, m, data.add_liquidity)
        except ValueError as e:
            db.rollback()
            raise HTTPException(400, str(e))
    db.commit()
    return {"market": market_card(db, m)}


@app.get("/api/markets/{slug}/comments")
def market_comments(slug: str, db: Session = Depends(get_db)):
    m = db.query(Market).filter(Market.slug == slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    comments = (
        db.query(Comment)
        .filter(Comment.market_id == m.id)
        .order_by(Comment.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "comments": [
            {
                "id": c.id,
                "user": c.user.username,
                "body": c.body,
                "created_at": c.created_at.isoformat() + "Z",
            }
            for c in comments
        ]
    }


@app.post("/api/markets/{slug}/comments")
def post_comment(slug: str, data: CommentIn, user: Optional[User] = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    u = require_user(user)
    m = db.query(Market).filter(Market.slug == slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    c = Comment(market_id=m.id, user_id=u.id, body=data.body.strip())
    db.add(c)
    db.commit()
    return {
        "comment": {
            "id": c.id, "user": u.username, "body": c.body,
            "created_at": c.created_at.isoformat() + "Z",
        }
    }


# ------------------------------------------------------------ orders ------


@app.post("/api/orders")
def place_order(data: OrderIn, user: Optional[User] = Depends(get_current_user),
                db: Session = Depends(get_db)):
    u = require_user(user)
    m = db.query(Market).filter(Market.slug == data.slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    if data.outcome not in ("yes", "no") or data.side not in ("buy", "sell"):
        raise HTTPException(400, "Invalid outcome or side")
    limit_price = None
    if data.order_type == "limit":
        if data.price is None or not (0.01 <= data.price <= 0.99):
            raise HTTPException(400, "Limit price must be between 0.01 and 0.99")
        limit_price = data.price
    try:
        report = engine.execute_order(db, m, u, data.outcome, data.side, data.size, limit_price)
    except ValueError as e:
        db.rollback()
        raise HTTPException(400, str(e))
    db.commit()
    db.refresh(u)
    return {"fill": report, "balance": r2(u.usdc_balance)}


@app.delete("/api/orders/{order_id}")
def cancel_order(order_id: int, user: Optional[User] = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    u = require_user(user)
    try:
        engine.cancel_order(db, u, order_id)
    except ValueError as e:
        db.rollback()
        raise HTTPException(400, str(e))
    db.commit()
    return {"ok": True}


@app.get("/api/orders/open")
def open_orders(user: Optional[User] = Depends(get_current_user), db: Session = Depends(get_db)):
    u = require_user(user)
    orders = (
        db.query(Order)
        .filter(Order.user_id == u.id, Order.status.in_(["open", "partial"]))
        .order_by(Order.created_at.desc())
        .all()
    )
    return {
        "orders": [
            {
                "id": o.id,
                "market_slug": o.market.slug,
                "market_question": o.market.question,
                "outcome": o.outcome,
                "side": o.side,
                "otype": o.otype,
                "price": r4(o.price),
                "size": r2(o.size),
                "filled": r2(o.filled),
                "status": o.status,
                "created_at": o.created_at.isoformat() + "Z",
            }
            for o in orders
        ]
    }


# ------------------------------------------------------------ portfolio ---


@app.get("/api/portfolio")
def portfolio(user: Optional[User] = Depends(get_current_user), db: Session = Depends(get_db)):
    u = require_user(user)
    positions = (
        db.query(Position)
        .filter(Position.user_id == u.id, Position.shares > 1e-6)
        .all()
    )
    pos_rows = []
    redeemable = 0
    total_value = 0.0
    total_cost = 0.0
    for p in positions:
        m = p.market
        value = engine.position_value(p, m)
        cost = p.shares * p.avg_price
        total_value += value
        total_cost += cost
        can_redeem = m.status == "resolved"
        if can_redeem and ((m.resolution == p.outcome) or m.resolution == "void"):
            redeemable += 1
        pos_rows.append(
            {
                "market_slug": m.slug,
                "market_question": m.question,
                "category": m.category,
                "icon": m.icon,
                "color": m.color,
                "status": m.status,
                "resolution": m.resolution,
                "outcome": p.outcome,
                "shares": r2(p.shares),
                "avg_price": r4(p.avg_price),
                "current_price": r4(m.yes_mid if p.outcome == "yes" else engine.no_mid(m)),
                "value": r2(value),
                "cost": r2(cost),
                "pnl": r2(value - cost),
                "redeemable": can_redeem,
            }
        )
    pos_rows.sort(key=lambda r: -abs(r["pnl"]))
    txs = (
        db.query(Transaction)
        .filter(Transaction.user_id == u.id)
        .order_by(Transaction.created_at.desc())
        .limit(60)
        .all()
    )
    return {
        "balance": r2(u.usdc_balance),
        "portfolio_value": r2(total_value),
        "total_value": r2(u.usdc_balance + total_value),
        "unrealized_pnl": r2(total_value - total_cost),
        "realized_pnl": r2(u.realized_pnl),
        "volume_traded": r2(u.volume_traded),
        "positions": pos_rows,
        "redeemable_count": redeemable,
        "transactions": [
            {
                "id": t.id,
                "type": t.type,
                "amount": r2(t.amount),
                "meta": t.meta,
                "created_at": t.created_at.isoformat() + "Z",
            }
            for t in txs
        ],
    }


@app.post("/api/portfolio/redeem")
def redeem(data: RedeemIn, user: Optional[User] = Depends(get_current_user),
           db: Session = Depends(get_db)):
    u = require_user(user)
    m = db.query(Market).filter(Market.slug == data.slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    try:
        payout = engine.redeem_positions(db, u, m)
    except ValueError as e:
        db.rollback()
        raise HTTPException(400, str(e))
    db.commit()
    db.refresh(u)
    return {"payout": payout, "balance": r2(u.usdc_balance)}


@app.post("/api/wallet/faucet")
def faucet(user: Optional[User] = Depends(get_current_user), db: Session = Depends(get_db)):
    u = require_user(user)
    last = (
        db.query(Transaction)
        .filter(Transaction.user_id == u.id, Transaction.type == "faucet")
        .order_by(Transaction.created_at.desc())
        .first()
    )
    if last and (utcnow() - last.created_at).total_seconds() < 60:
        raise HTTPException(400, "Faucet available once per minute - try again shortly")
    u.usdc_balance = round(u.usdc_balance + 1000.0, 4)
    db.add(Transaction(user_id=u.id, type="faucet", amount=1000.0,
                       meta="Arc testnet USDC faucet"))
    db.commit()
    return {"balance": r2(u.usdc_balance), "added": 1000}


# ------------------------------------------------------------ liquidity / rewards


@app.post("/api/markets/{slug}/liquidity")
def add_liquidity_route(slug: str, data: LiquidityIn, user: Optional[User] = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    u = require_user(user)
    m = db.query(Market).filter(Market.slug == slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    try:
        engine.add_liquidity(db, u, m, data.amount)
    except ValueError as e:
        db.rollback()
        raise HTTPException(400, str(e))
    db.commit()
    return {"ok": True, "balance": r2(u.usdc_balance), "liquidity": r2(m.liquidity)}


@app.delete("/api/markets/{slug}/liquidity")
def remove_liquidity_route(slug: str, data: LiquidityRemoveIn,
                           user: Optional[User] = Depends(get_current_user),
                           db: Session = Depends(get_db)):
    u = require_user(user)
    m = db.query(Market).filter(Market.slug == slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    try:
        got = engine.remove_liquidity(db, u, m, data.shares)
    except ValueError as e:
        db.rollback()
        raise HTTPException(400, str(e))
    db.commit()
    return {"ok": True, "withdrawn": r2(got), "balance": r2(u.usdc_balance)}


@app.post("/api/markets/{slug}/claim-rewards")
def claim_rewards_route(slug: str, user: Optional[User] = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    u = require_user(user)
    m = db.query(Market).filter(Market.slug == slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    got = engine.claim_rewards(db, u, m)
    db.commit()
    return {"claimed": r2(got), "balance": r2(u.usdc_balance)}


@app.get("/api/rewards")
def rewards(user: Optional[User] = Depends(get_current_user), db: Session = Depends(get_db)):
    markets = db.query(Market).filter(Market.status == "active").order_by(Market.reward_rate.desc()).all()
    rows = [
        {
            "slug": m.slug,
            "question": m.question,
            "category": m.category,
            "icon": m.icon,
            "color": m.color,
            "liquidity": r2(m.liquidity),
            "lp_shares": r2(m.lp_shares),
            "reward_rate": r2(m.reward_rate),
            "volume": r2(m.volume),
        }
        for m in markets
    ]
    my = []
    if user:
        lps = db.query(LiquidityPosition).filter(LiquidityPosition.user_id == user.id).all()
        for lp in lps:
            engine.accrue_rewards(lp, lp.market)
            if lp.lp_shares > 0:
                my.append(
                    {
                        "market_slug": lp.market.slug,
                        "market_question": lp.market.question,
                        "lp_shares": r2(lp.lp_shares),
                        "pool_share": r4(lp.lp_shares / lp.market.lp_shares) if lp.market.lp_shares else 0,
                        "rewards_accrued": r2(lp.rewards_accrued),
                        "daily_rate": r2(lp.market.reward_rate * (lp.lp_shares / lp.market.lp_shares)) if lp.market.lp_shares else 0,
                    }
                )
    db.commit()
    return {"markets": rows, "my_positions": my}


# ------------------------------------------------------------ social ------


@app.get("/api/activity")
def activity(limit: int = 40, db: Session = Depends(get_db)):
    trades = (
        db.query(Trade)
        .order_by(Trade.created_at.desc())
        .limit(min(limit, 80))
        .all()
    )
    return {"trades": [trade_row(t) for t in trades]}


@app.get("/api/leaderboard")
def leaderboard(db: Session = Depends(get_db)):
    users = db.query(User).filter(User.is_admin.is_(False)).all()
    rows = []
    for u in users:
        positions = db.query(Position).filter(Position.user_id == u.id, Position.shares > 1e-6).all()
        unreal = sum(engine.unrealized_pnl(p, p.market) for p in positions)
        pv = sum(engine.position_value(p, p.market) for p in positions)
        rows.append(
            {
                "username": u.username,
                "wallet": u.wallet_address,
                "profit": r2(u.realized_pnl + unreal),
                "realized": r2(u.realized_pnl),
                "volume": r2(u.volume_traded),
                "positions": len(positions),
                "portfolio_value": r2(u.usdc_balance + pv),
            }
        )
    rows.sort(key=lambda r: -r["profit"])
    for i, r in enumerate(rows):
        r["rank"] = i + 1
    return {"leaderboard": rows[:50]}


@app.get("/api/stats")
def stats(db: Session = Depends(get_db)):
    cutoff = utcnow() - timedelta(hours=24)
    vol24 = (
        db.query(func.coalesce(func.sum(Trade.notional), 0.0))
        .filter(Trade.created_at >= cutoff)
        .scalar()
    )
    return {
        "total_volume": r2(db.query(func.coalesce(func.sum(Market.volume), 0.0)).scalar() or 0),
        "volume_24h": r2(vol24 or 0),
        "active_markets": db.query(Market).filter(Market.status == "active").count(),
        "resolved_markets": db.query(Market).filter(Market.status == "resolved").count(),
        "traders": db.query(User).count(),
        "total_liquidity": r2(db.query(func.coalesce(func.sum(Market.liquidity), 0.0))
                              .filter(Market.status == "active").scalar() or 0),
    }


# ------------------------------------------------------------ admin -------


@app.post("/api/admin/resolve")
def admin_resolve(data: ResolveIn, user: Optional[User] = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    u = require_user(user)
    if not u.is_admin:
        raise HTTPException(403, "Admin only")
    m = db.query(Market).filter(Market.slug == data.slug).first()
    if not m:
        raise HTTPException(404, "Market not found")
    try:
        engine.resolve_market(db, m, data.resolution)
    except ValueError as e:
        db.rollback()
        raise HTTPException(400, str(e))
    db.commit()
    return {"ok": True, "slug": m.slug, "resolution": m.resolution}
