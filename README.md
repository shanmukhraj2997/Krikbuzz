# Krikbuzz Live — AI-Powered Real-Time Cricket Match Centre

A competition-ready full-stack real-time cricket platform built with **Next.js (App Router + TypeScript + Tailwind CSS)**, **FastAPI (Python)**, **SQLAlchemy 2.x + Alembic**, **PostgreSQL**, **Redis Pub/Sub**, **native WebSockets**, and a configurable **Gemini / Groq AI adapter**.

> **Design Direction:** *Stadium Night* — deep navy floodlit canvas, charcoal-navy cards, emerald & lime live accents, amber boundary highlights, crisp `tabular-nums` scoreboard typography, responsive desktop + mobile layout, and a subtle CSS/SVG 3D cricket ball with optional Spline scene embed (`NEXT_PUBLIC_SPLINE_SCENE_URL`).

## Features
- **Always-Live Demo Match Simulator (`demo`):** Generates realistic T20 deliveries (dots, singles, doubles, triples, 4s, 6s, wides, no-balls, wickets) every 2.5s, cycles innings continuously, tracks strike rotation, and uses PostgreSQL advisory locks to prevent duplicate simulators across instances.
- **Accurate Cricket Scoring:** Legal balls vs. extras (`WD`, `NB`), cricket overs notation (`10.3`), run rate `(runs / legal_balls) * 6`, all derived from persisted `Ball` records.
- **Real-Time WebSockets + Gap-Free Replay:** Native `/ws?matchId=demo&since=N` powered by Redis Pub/Sub using a race-safe *subscribe → buffer → DB replay → drain → live* algorithm.
- **Over Predictions & Live Leaderboard:** Predict `0-5`, `6-10`, or `11+` runs before the next over starts. Enforced via database uniqueness & atomic lock checks. Scoring: exact `+10`, adjacent `+3`, else `0`.
- **Moderated Fan Chat:** Real-time community chat with Redis sliding-window rate limiting (**5 msgs / 10s**, HTTP `429`) and pre-persist AI moderation (HTTP `422` for abusive content).
- **Three Decoupled AI Services (Gemini / Groq / Mock):**
  1. **Async Ball-by-Ball Commentary:** Non-blocking batched worker with retry/backoff and observable queue status.
  2. **Ask the Match (`Krikbuzz AI`):** Fetches verified PostgreSQL facts, grounds the LLM strictly on them, validates numerical claims, and honestly refuses unsupported questions.
  3. **Chat Moderation:** Short structured safety check with conservative local fallback during outages.
- **Auth & Server-Side RBAC:** Bcrypt password hashing, JWT bearer auth, signup always assigns `role=fan`, server-enforced `admin` panel (`/admin` & `POST /api/matches/{id}/simulate`).

## Architecture
```mermaid
flowchart LR
    Sim["Demo Simulator (2.5s)"] --> DB[("PostgreSQL")]
    Sim --> Redis[("Redis Pub/Sub & Rate Limits")]
    Sim -.-> Q["Async AI Commentary Queue"]
    Q --> AI["AI Adapter (Gemini / Groq / Mock)"]
    Q --> DB
    Q --> Redis
    Redis --> WS["FastAPI WebSocket Hub"]
    WS --> UI["Next.js Stadium Night UI"]
    UI --> API["FastAPI REST API"]
    API --> DB
    API --> Redis
    API --> AI
```

## Project Structure
```text
.
├── backend/
│   ├── alembic/              # Schema migrations (0001_initial_schema.py)
│   ├── app/
│   │   ├── ai/               # Provider adapter, commentary queue, Ask AI, moderation
│   │   ├── api/routes/       # health, auth, matches, predictions, chat, ask, admin, ws
│   │   ├── core/             # config, bcrypt/JWT security, deps, redis_client
│   │   ├── database/         # SQLAlchemy Base & async session
│   │   ├── models/           # User, Match, Ball, Prediction, ChatMessage
│   │   ├── schemas/          # Pydantic request/response contracts
│   │   ├── services/         # auth, scoring, ball, prediction, chat
│   │   ├── simulator/        # cricket_engine & demo_simulator
│   │   ├── websocket/        # Redis pubsub & race-safe manager
│   │   └── workers/          # standalone commentary worker
│   ├── tests/                # 15 pytest integration & unit tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app/                  # /, /match/[id], /login, /signup, /admin
│   ├── components/           # Scoreboard, Commentary, Predictions, Leaderboard, Chat, AI, 3D Ball
│   ├── hooks/                # useMatchSocket (auto-reconnect + since=N replay)
│   ├── services/             # typed FastAPI client
│   ├── types/                # shared TypeScript interfaces
│   └── Dockerfile
├── infra/docker-compose.yml  # PostgreSQL, Redis, Backend, Worker, Frontend
├── scripts/load_test_ws.py   # 50-client concurrent WebSocket load test
├── docs/                     # ARCHITECTURE.md, API.md, DATABASE.md, COMPETITION_WALKTHROUGH.md
├── .stitch/DESIGN.md         # Stadium Night design system spec
└── .env.example
```

## Local Setup (Windows PowerShell)

### 1. Configure Environment
```powershell
Copy-Item .env.example .env
# Edit .env to set DATABASE_URL, REDIS_URL, JWT_SECRET_KEY, and optional AI keys.
# Leave AI_PROVIDER=mock for offline/keyless demo mode, or set AI_PROVIDER=gemini / groq.
```

### 2. Option A — Full Stack via Docker Compose
```powershell
docker compose -f infra/docker-compose.yml up --build
```
- Frontend: http://localhost:3000 (redirects to `/match/demo`)
- Backend API & Docs: http://localhost:8000/docs
- Seeded Admin: `admin@krikbuzz.app` / `AdminChangeMe123!` (change in `.env`!)

### 3. Option B — Native Local Development (PowerShell)

**Start PostgreSQL & Redis** (via Docker or local services):
```powershell
docker compose -f infra/docker-compose.yml up -d postgres redis
```

**Backend setup, migrations & server:**
```powershell
cd backend
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
*(In local dev without Postgres/Redis running, leaving `DATABASE_URL` default uses SQLite with automatic table creation and in-memory Pub/Sub fallback so you can try everything immediately.)*

**Optional standalone commentary worker** (in a second terminal when `RUN_COMMENTARY_WORKER=false` on the API):
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.workers.commentary_worker
```

**Frontend setup & dev server:**
```powershell
cd frontend
npm install
# Create frontend/.env.local if pointing to a custom backend URL:
# NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
# NEXT_PUBLIC_WS_BASE_URL=ws://localhost:8000
npm run dev
```

## Testing & 50-Client Load Test

**Run backend pytest suite (15 tests):**
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

**Run 50 concurrent WebSocket clients load test** (against a running backend):
```powershell
cd backend
.\.venv\Scripts\python.exe ..\scripts\load_test_ws.py --clients 50 --duration 15 --ws-url ws://localhost:8000/ws --match-id demo
```
Measures delivery reception, missing balls, duplicates, sequence ordering, and fan-out spread latency (target: `< 1000 ms`, zero errors/duplicates/out-of-order events).

## AI Configuration & Hallucination Prevention
```env
AI_PROVIDER=gemini   # or groq | mock
GEMINI_API_KEY=your-key-here
GEMINI_MODEL=gemini-2.0-flash
GROQ_API_KEY=your-key-here
GROQ_MODEL=llama-3.1-8b-instant
```
- Keys are **never** hardcoded or exposed to `NEXT_PUBLIC_*`.
- `Ask the Match` aggregates authoritative stats from PostgreSQL, feeds only those facts into the prompt, verifies every number in the AI reply, and returns an honest refusal for unsupported questions.

## Documentation Index
- [Architecture & 100k Scaling Guide](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [Database Schema & Integrity Constraints](docs/DATABASE.md)
- [Competition Walkthrough Cheat Sheet](docs/COMPETITION_WALKTHROUGH.md)
- [Stadium Night Design System](.stitch/DESIGN.md)

## Known Limitations & Production Next Steps
- In-memory Pub/Sub and rate-limit fallbacks are **single-process dev/test conveniences only**; always run Redis for multi-instance deployment.
- Reaching 100,000 concurrent WebSocket fans requires horizontal gateway scaling, Redis Cluster/NATS/Kafka fan-out, cached scoreboard reads, and PgBouncer connection pooling (detailed in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)).
- `recharts` is installed for future momentum/worm charts while keeping the initial match centre crisp and fast.
