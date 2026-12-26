# Krikbuzz Live — AI-Powered Real-Time Cricket Match Centre

A competition-ready full-stack real-time cricket platform built with **Next.js (App Router + TypeScript + Tailwind CSS)**, **FastAPI (Python)**, **SQLAlchemy 2.x + Alembic**, **PostgreSQL**, **Redis Pub/Sub**, **native WebSockets**, and a configurable **Gemini / Groq AI adapter**.

> 📐 **Documentation:** [System Architecture](ARCHITECTURE.md) · [Detailed Architecture Notes](docs/ARCHITECTURE.md) · [API Reference](docs/API.md) · [Database Schema](docs/DATABASE.md)

> **Design Direction:** *Premium Cricket Experience* — crisp white canvas (`#F7FAF7`), elevated `#FFFFFF` cards, deep forest & primary emerald scoreboard (`#164B35` / `#087A50`), light mint highlights (`#E8F5ED`), restrained champagne gold prestige accents (`#C7A45B` / `#F5EBD3`), `tabular-nums` scoreboard typography, responsive desktop + mobile layouts, live Recharts Manhattan chart, and a lightweight 3D cricket ball visual with optional Spline embed (`NEXT_PUBLIC_SPLINE_SCENE_URL`).

---

## 🌐 Live Demo

**Krikbuzz Live is deployed and publicly accessible.**

🏏 **Live Application:** https://krikbuzz-eight-murex.vercel.app/match/demo

🔗 **Backend Health Check:** https://krikbuzz-backend-58lw.onrender.com/api/health

💻 **GitHub Repository:** https://github.com/shanmukhraj2997/Krikbuzz

Explore the live cricket match centre, follow real-time ball-by-ball updates, interact with other fans, make over predictions, track leaderboard rankings, and experience the AI-powered cricket assistant.

> **Note:** The application runs an automated demonstration cricket match. Match scores and events are simulator-generated and are not official live cricket scores.

## 🚀 Production Deployment Architecture

Krikbuzz Live uses a distributed deployment architecture:

| Component | Technology | Deployment |
|---|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS | Vercel |
| Backend | Python, FastAPI | Render |
| Database | PostgreSQL | Neon |
| Realtime Messaging | Redis Pub/Sub | Upstash |
| AI Integration | Google Gemini and Groq | Cloud APIs |
| Communication | REST APIs and WebSockets | HTTPS / WSS |

The frontend communicates with the FastAPI backend through secure HTTPS requests and WebSocket connections. PostgreSQL maintains persistent application data, while Redis enables real-time event distribution and distributed chat rate limiting.

```mermaid
flowchart LR
    Sim["Demo Simulator (2.5s)"] --> DB[("PostgreSQL (Neon)")]
    Sim --> Redis[("Redis Pub/Sub & Rate Limits (Upstash)")]
    Sim -.-> Q["Async AI Commentary Queue"]
    Q --> AI["AI Adapter (Gemini / Groq / Mock)"]
    Q --> DB
    Q --> Redis
    Redis --> WS["FastAPI WebSocket Hub (Render)"]
    WS --> UI["Next.js Match Centre (Vercel)"]
    UI --> API["FastAPI REST API (Render)"]
    API --> DB
    API --> Redis
    API --> AI
```

## Features
- **Always-Live Demo Match Simulator (`demo`):** Generates realistic T20 deliveries (dots, singles, doubles, triples, 4s, 6s, wides, no-balls, wickets) every 2.5s, cycles innings continuously, tracks strike rotation, and uses PostgreSQL advisory locks to prevent duplicate simulators across instances.
- **Accurate Cricket Scoring:** Legal balls vs. extras (`WD`, `NB`), cricket overs notation (`10.3`), run rate `(runs / legal_balls) * 6`, all derived from persisted `Ball` records.
- **Real-Time WebSockets + Gap-Free Replay:** Native `/ws?matchId=demo&since=N` powered by Redis Pub/Sub using a race-safe *subscribe → buffer → DB replay → drain → live* algorithm with gap recovery.
- **Over Predictions & Live Leaderboard:** Predict `0-5`, `6-10`, or `11+` runs before the next over starts. Enforced via database uniqueness & atomic row-locking checks. Scoring: exact `+10`, adjacent `+3`, else `0`.
- **Moderated Fan Chat:** Real-time community chat with atomic Redis Lua sliding-window rate limiting (**5 msgs / 10s**, HTTP `429`) and pre-persist AI moderation (HTTP `422` for abusive content).
- **Three Decoupled AI Services (Gemini / Groq / Mock):**
  1. **Async Ball-by-Ball Commentary:** Non-blocking batched worker with retry/backoff and observable queue status.
  2. **Ask the Match (`Krikbuzz AI`):** Strict 6-step DB-grounded pipeline with prompt-injection defense, out-of-scope refusal, unknown-player refusal, numerical validation, and secret-leak redaction.
  3. **Chat Moderation:** Short structured safety check with conservative local fallback during outages.
- **Live Momentum Chart & Auth RBAC:** Recharts runs-per-over chart, bcrypt password hashing, JWT bearer auth, signup always assigns `role=fan`, and server-enforced `admin` panel (`/admin` & `POST /api/matches/{id}/simulate`).

## 🛡️ Engineering, Reliability & Security

The application incorporates several production-oriented engineering practices:

- JWT-based authentication and server-enforced role authorization.
- Password hashing and protected administrator operations.
- PostgreSQL constraints and transaction-safe booking-style concurrency controls for predictions and match data.
- Sequence-based ball storage and missed-event replay for reconnecting WebSocket clients.
- Redis Pub/Sub for cross-instance event broadcasting.
- Dedicated long-lived Redis Pub/Sub connections.
- AI provider timeout handling, error sanitization and provider fallback.
- Database-grounded AI responses with numerical validation and prompt-injection protection.
- Environment-based secret management, with API credentials kept on the backend.
- Automated backend tests covering authentication, scoring, concurrency, predictions, chat, WebSocket replay, Redis security and AI guardrails.

## Project Structure
```text
.
├── backend/
│   ├── alembic/              # Schema migrations (0001_initial_schema.py)
│   ├── app/
│   │   ├── ai/               # Provider adapter, commentary queue, Ask AI, moderation
│   │   ├── api/routes/       # health, auth, matches, predictions, chat, ask, admin, ws
│   │   ├── core/             # config, bcrypt/JWT security, deps, redis_client
│   │   ├── database/         # SQLAlchemy Base, locks & async session
│   │   ├── models/           # User, Match, Ball, Prediction, ChatMessage
│   │   ├── schemas/          # Pydantic request/response contracts
│   │   ├── services/         # auth, scoring, ball, prediction, chat
│   │   ├── simulator/        # cricket_engine & demo_simulator
│   │   ├── websocket/        # Redis pubsub & race-safe manager
│   │   └── workers/          # standalone commentary worker
│   ├── tests/                # 49 pytest integration, concurrency & security tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app/                  # /, /match/[id], /login, /signup, /admin
│   ├── components/           # Scoreboard, Commentary, Predictions, Leaderboard, Chat, AI, Chart, 3D Ball
│   ├── hooks/                # useMatchSocket (auto-reconnect + since=N replay)
│   ├── lib/                  # utils & server-only Upstash Redis client
│   ├── services/             # typed FastAPI client
│   ├── types/                # shared TypeScript interfaces
│   └── Dockerfile
├── infra/docker-compose.yml  # PostgreSQL, Redis, Backend, Worker, Frontend
├── scripts/load_test_ws.py   # 50-client concurrent WebSocket load test
├── docs/                     # ARCHITECTURE.md, API.md, DATABASE.md, COMPETITION_WALKTHROUGH.md
├── .stitch/DESIGN.md         # Premium Cricket design system spec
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
- Seeded Admin: `admin@krikbuzz.app` / `AdminChangeMe123!` (override in production env!)

### 3. Option B — Native Local Development (PowerShell)

**Start PostgreSQL & Redis** (via Docker or cloud Neon/Upstash URLs in `.env`):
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
*(In local dev without Postgres/Redis running, leaving `DATABASE_URL` default uses SQLite with automatic table creation and in-memory Pub/Sub fallback.)*

**Optional standalone commentary worker** (when `RUN_COMMENTARY_WORKER=false` on the API):
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.workers.commentary_worker
```

**Frontend setup & dev server:**
```powershell
cd frontend
npm install
npm run dev
```

## Testing & 50-Client Load Test

**Run backend pytest suite (49 tests):**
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
GEMINI_MODEL=gemini-3.5-flash-lite
GROQ_API_KEY=your-key-here
GROQ_MODEL=openai/gpt-oss-20b
```
- Gemini API keys are sent via the `x-goog-api-key` HTTP header (never in request URLs).
- Keys are **never** hardcoded, logged, or exposed to `NEXT_PUBLIC_*`.
- `Ask the Match` aggregates authoritative stats from PostgreSQL, feeds only relevant facts into the prompt, validates every number in the AI reply, and returns an honest refusal for out-of-scope or unsupported questions.

## Documentation Index
- [Architecture & 100k Scaling Guide](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [Database Schema & Integrity Constraints](docs/DATABASE.md)
- [Competition Walkthrough Cheat Sheet](docs/COMPETITION_WALKTHROUGH.md)
- [Premium Cricket Design System](.stitch/DESIGN.md)

## 🔮 Future Enhancements

Potential improvements include:

- Push notifications for wickets and important match events.
- Progressive Web App support with offline scorecard access.
- Voice-enabled Ask the Match.
- AI-generated innings summaries and match highlights.
- Horizontal WebSocket scaling for larger audiences.
- Advanced match analytics and predictive visualizations.

## 👨‍💻 Project Summary

**Krikbuzz Live** demonstrates how modern full-stack engineering, real-time communication, persistent data management and generative AI can come together to create an engaging sports application.

From a continuously running cricket simulator and gap-free WebSocket replay to AI-powered commentary, intelligent match queries, fan predictions and interactive chat, the platform brings multiple technologies together in one unified cricket experience.

The project was developed with a focus on scalability, reliability, security, responsive user experience and practical AI integration.

**Built for cricket fans. Powered by real-time technology. Enhanced by AI.**

---

⭐ **Thank you for exploring Krikbuzz Live!**

If you find the project interesting, consider giving the repository a star on GitHub.

**Live Demo:** https://krikbuzz-eight-murex.vercel.app/match/demo
