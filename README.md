# Arcmarket

A Polymarket-style prediction market platform built for the **Arc blockchain** ecosystem. Trade on the outcome of real-world events with a fully functional order book, share pricing, liquidity pools, and social features.

> **Status:** fully playable paper-trading platform with a live matching engine, simulated market maker, and demo wallets. On-chain settlement contracts for Arc (EVM-compatible) are the next milestone — the REST API and data models are designed so a contract layer can be swapped in behind the same endpoints.

## Features

- **Prediction markets** — binary Yes/No markets with categories (politics, crypto, sports, pop culture), resolution dates, and admin resolution flow
- **Order book trading** — limit orders with a price-time priority matching engine (`backend/engine.py`), live bid/ask spread and depth
- **Share pricing & charts** — continuous price history per market, candlestick-style price chart and sparklines on the frontend
- **Liquidity provision** — deposit/withdraw liquidity into markets, earn fees, track positions
- **Portfolio** — open positions, average entry price, mark-to-market P/L, redeem winnings after resolution
- **Rewards & leaderboard** — liquidity mining rewards, trader rankings by P/L and volume
- **Social** — comments per market, activity feed of trades across the platform
- **Auth** — register/login with hashed passwords + bearer tokens, one-click demo login with pre-funded accounts
- **Simulated ecosystem** — seeded bot traders and comments keep markets moving and lively from the first second (`backend/sim.py`, `backend/seed.py`)

## Tech stack

| Layer     | Technology                                                  |
|-----------|-------------------------------------------------------------|
| Backend   | Python 3, FastAPI, SQLAlchemy 2, SQLite                     |
| Frontend  | Nuxt 3 (Vue 3), Tailwind CSS, custom canvas price charts    |
| Trading   | Order-book matching engine with bot market makers           |
| Auth      | Password hashing (PBKDF2) + bearer tokens                   |

## Project structure

```
├── backend/
│   ├── main.py        # uvicorn entrypoint
│   ├── routes.py      # all REST endpoints (27 routes under /api)
│   ├── db.py          # SQLAlchemy models (User, Market, Order, Trade, Position…)
│   ├── engine.py      # order matching engine
│   ├── sim.py         # bot market-maker / trader simulation loop
│   ├── seed.py        # demo markets, users, comments
│   ├── security.py    # password hashing, tokens, wallet addresses
│   └── requirements.txt
├── components/        # Vue components (OrderBook, PriceChart, TradePanel…)
├── composables/       # useApi, useAuth, useFormat, useToast
├── pages/             # index, market/[slug], create, portfolio, leaderboard,
│                      # activity, rewards
├── server/routes/     # Nuxt server proxy → FastAPI
├── scripts/
│   ├── dev.sh         # starts backend (8000) + frontend (3000) together
│   └── test_backend.py# end-to-end backend smoke test
├── app.vue / error.vue
├── nuxt.config.ts
└── package.json
```

## Quickstart

**Backend**

```bash
cd backend
pip install -r requirements.txt
python3 -m uvicorn main:app --host 127.0.0.1 --port 8000
# A fresh SQLite DB (backend/arcmarket.db) is created and seeded on first start.
```

**Frontend**

```bash
npm install        # or: bun install
npm run dev        # or: bun run dev  (starts FastAPI + Nuxt via scripts/dev.sh)
```

Open `http://localhost:3000`. Use **demo login** for an instant pre-funded account, or register a new one. The wallet faucet tops up demo funds.

**Smoke test** (with the backend running):

```bash
python3 scripts/test_backend.py
```

## API overview

All routes live under `/api` — full list in `backend/routes.py`:

- `POST /api/auth/register` · `POST /api/auth/login` · `POST /api/auth/demo-login` · `GET /api/auth/me`
- `GET /api/markets` · `GET /api/markets/{slug}` · `.../history` · `.../book` · `.../trades` · `POST /api/markets`
- `POST /api/orders` · `DELETE /api/orders/{id}` · `GET /api/orders/open`
- `GET /api/portfolio` · `POST /api/portfolio/redeem` · `POST /api/wallet/faucet`
- `POST /api/markets/{slug}/liquidity` · `DELETE .../liquidity` · `POST .../claim-rewards` · `GET /api/rewards`
- `GET /api/activity` · `GET /api/leaderboard` · `GET /api/stats` · `POST /api/admin/resolve`
- `GET/POST /api/markets/{slug}/comments`

## Roadmap

1. **Arc chain settlement** — ERC-1155 conditional-token contracts, CLOB settlement on Arc (EVM-compatible), wallet connect
2. **Real custody** — non-custodial wallet flows replacing demo balances
3. **Oracle resolution** — UMA-style optimistic oracle for market resolution
4. **Order book hardening** — partial fills with fee tiers, cancel-all, websocket streams
