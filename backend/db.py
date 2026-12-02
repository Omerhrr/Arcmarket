"""arcmarket — database layer (SQLAlchemy 2.0 + SQLite)."""
import os
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

DB_PATH = os.path.join(os.path.dirname(__file__), "arcmarket.db")

engine = create_engine(
    f"sqlite:///{DB_PATH}",
    connect_args={"check_same_thread": False},
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    return datetime.utcnow()


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(200))
    wallet_address: Mapped[str] = mapped_column(String(50), unique=True)
    usdc_balance: Mapped[float] = mapped_column(Float, default=0.0)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_bot: Mapped[bool] = mapped_column(Boolean, default=False)
    volume_traded: Mapped[float] = mapped_column(Float, default=0.0)
    realized_pnl: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    positions: Mapped[list["Position"]] = relationship(back_populates="user")
    liquidity: Mapped[list["LiquidityPosition"]] = relationship(back_populates="user")


class Market(Base):
    __tablename__ = "markets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    question: Mapped[str] = mapped_column(String(250))
    description: Mapped[str] = mapped_column(Text, default="")
    rules: Mapped[str] = mapped_column(Text, default="")
    resolution_source: Mapped[str] = mapped_column(String(200), default="")
    category: Mapped[str] = mapped_column(String(50), index=True)
    icon: Mapped[str] = mapped_column(String(10), default="📊")
    color: Mapped[str] = mapped_column(String(20), default="#14b8a6")
    end_date: Mapped[datetime] = mapped_column(DateTime, index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | pending | resolved
    resolution: Mapped[str | None] = mapped_column(String(10), nullable=True)  # yes | no | void
    featured: Mapped[bool] = mapped_column(Boolean, default=False)
    yes_mid: Mapped[float] = mapped_column(Float, default=0.50)  # current YES probability
    open_price: Mapped[float] = mapped_column(Float, default=0.50)
    volume: Mapped[float] = mapped_column(Float, default=0.0)  # USDC notional
    liquidity: Mapped[float] = mapped_column(Float, default=0.0)  # USDC backing synthetic depth
    lp_shares: Mapped[float] = mapped_column(Float, default=0.0)  # total LP shares outstanding
    reward_rate: Mapped[float] = mapped_column(Float, default=0.0)  # USDC emitted per day to LPs
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    created_by: Mapped["User"] = relationship()


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True)
    outcome: Mapped[str] = mapped_column(String(4))  # yes | no
    side: Mapped[str] = mapped_column(String(4))  # buy | sell
    otype: Mapped[str] = mapped_column(String(10))  # market | limit
    price: Mapped[float] = mapped_column(Float)  # limit price (0..1)
    size: Mapped[float] = mapped_column(Float)  # shares
    filled: Mapped[float] = mapped_column(Float, default=0.0)
    avg_fill: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(12), default="open")  # open|partial|filled|cancelled
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    user: Mapped["User"] = relationship()
    market: Mapped["Market"] = relationship()


class Trade(Base):
    __tablename__ = "trades"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True)
    taker_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    maker_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)  # NULL = pool
    outcome: Mapped[str] = mapped_column(String(4))
    side: Mapped[str] = mapped_column(String(4))  # taker side
    price: Mapped[float] = mapped_column(Float)
    shares: Mapped[float] = mapped_column(Float)
    notional: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(10), default="user")  # user | bot
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    market: Mapped["Market"] = relationship()
    taker: Mapped["User"] = relationship(foreign_keys=[taker_id])
    maker: Mapped["User"] = relationship(foreign_keys=[maker_id])

    __table_args__ = (Index("ix_trades_market_ts", "market_id", "created_at"),)


class Position(Base):
    __tablename__ = "positions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True)
    outcome: Mapped[str] = mapped_column(String(4))
    shares: Mapped[float] = mapped_column(Float, default=0.0)
    avg_price: Mapped[float] = mapped_column(Float, default=0.0)  # avg cost per share
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped["User"] = relationship(back_populates="positions")
    market: Mapped["Market"] = relationship()

    __table_args__ = (UniqueConstraint("user_id", "market_id", "outcome", name="uq_position"),)


class LiquidityPosition(Base):
    __tablename__ = "liquidity_positions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True)
    lp_shares: Mapped[float] = mapped_column(Float, default=0.0)
    contributed: Mapped[float] = mapped_column(Float, default=0.0)  # USDC deposited
    rewards_accrued: Mapped[float] = mapped_column(Float, default=0.0)
    last_accrued_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped["User"] = relationship(back_populates="liquidity")
    market: Mapped["Market"] = relationship()

    __table_args__ = (UniqueConstraint("user_id", "market_id", name="uq_liq_position"),)


class PricePoint(Base):
    __tablename__ = "price_points"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True)
    price: Mapped[float] = mapped_column(Float)  # YES probability 0..1
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    __table_args__ = (Index("ix_pp_market_ts", "market_id", "ts"),)


class Comment(Base):
    __tablename__ = "comments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped["User"] = relationship()
    market: Mapped["Market"] = relationship()


class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str] = mapped_column(String(20))  # faucet|trade|redeem|reward|liq_add|liq_remove|signup_bonus
    amount: Mapped[float] = mapped_column(Float)  # signed USDC
    market_id: Mapped[int | None] = mapped_column(ForeignKey("markets.id"), nullable=True)
    meta: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    user: Mapped["User"] = relationship()
    market: Mapped["Market"] = relationship()


def init_db() -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    Base.metadata.create_all(engine)
    with engine.connect() as conn:
        conn.exec_driver_sql("PRAGMA journal_mode=WAL")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
