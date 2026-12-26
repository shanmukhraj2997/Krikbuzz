# Krikbuzz Live — System Architecture

> Comprehensive technical architecture reference for the deployed **Krikbuzz Live** application. Every component, path, table, constraint, endpoint, and test documented below reflects the actual repository implementation. Proposed future scaling components are explicitly labelled.

---

## 1. System Overview

**Krikbuzz Live** is an AI-powered, real-time cricket match centre that separates **low-latency live score delivery** from **durable database persistence** and **asynchronous AI enrichment**.

Its core design objectives are:
- **Always-live experience:** Continuously stream realistic simulated T20 deliveries (`matchId=demo`) every 2.5 seconds without depending on third-party cricket feeds.
- **Zero missed deliveries:** Persist every delivery with a monotonically increasing sequence number before publishing, and provide race-safe reconnect replay (`?since=N`).
- **Concurrency safety:** Enforce prediction uniqueness, over-start locking, and atomic ball sequencing at the database layer.
- **Decoupled, honest AI:** Provide live ball-by-ball commentary, database-grounded match Q&A (`Krikbuzz AI`), and fan-chat moderation — without ever blocking live score delivery or fabricating match statistics.
- **Production-oriented security:** Server-side JWT RBAC, bcrypt password hashing, header-based AI credentials, secret redaction in logs/errors, and strict prompt-injection defenses.

---

## 2. Technology Stack

| Layer | Technologies | Notes |
|---|---|---|
| Frontend | Next.js 15 (`15.5.31`, App Router), React 19, TypeScript, Tailwind CSS 3 | Deployed on Vercel; uses Lucide React icons, Framer Motion, and Recharts 3 (`3.11.3`) |
| Frontend Server Utility | `@upstash/redis` | Server-only client scaffolded in `frontend/lib/redis.ts` (not imported by `"use client"` components) |
| Backend | Python 3.12 (Docker) / 3.13 (local), FastAPI, Pydantic v2, `pydantic-settings` | Deployed on Render (`uvicorn app.main:app`) |
| ORM & Migrations | SQLAlchemy 2.x (`asyncio` + `asyncpg` runtime; sync `psycopg` migrations), Alembic | Supports PostgreSQL (Neon) and SQLite (local/test) |
| Realtime & Rate Limiting | Native FastAPI WebSockets + `redis-py` (`redis.asyncio`) | Upstash Redis TLS (`rediss://`) for Pub/Sub and atomic Lua sliding-window rate limiting |
| Auth & Security | `PyJWT`, `bcrypt` | HS256 JWT bearer tokens; server-enforced `fan` and `admin` roles |
| AI Providers | Google Gemini REST API (`gemini-3.5-flash-lite` primary), Groq REST API (`openai/gpt-oss-20b` secondary), `mock` mode | Direct `httpx` REST adapter in `backend/app/ai/provider.py` (no mandatory LangChain/LangGraph dependency) |
| Containerization & Testing | Docker, Docker Compose (`infra/docker-compose.yml`), `pytest`, `pytest-asyncio`, `httpx` | Automated test suite (49 tests) + `scripts/load_test_ws.py` |

---

## 3. Production Deployment Architecture

| Component | Platform | Responsibility | Public URL |
|---|---|---|---|
| Frontend | **Vercel** | Serves the Next.js App Router UI and static assets (`frontend/`) | https://krikbuzz-eight-murex.vercel.app |
| Backend API & WS Hub | **Render** | Single FastAPI service (`backend/`, `app.main:app`) hosting REST API, WebSocket hub, in-process demo simulator, and in-process commentary worker | https://krikbuzz-backend-58lw.onrender.com |
| Health Check | **Render** | Liveness endpoint returning `{"status": "ok"}` | https://krikbuzz-backend-58lw.onrender.com/api/health |
| Database | **Neon** | Managed serverless PostgreSQL 18 (direct non-pooled hostname used for Alembic and the simulator's session-level advisory lock) | Private (configured via env vars) |
| Pub/Sub & Rate Limiting | **Upstash** | Managed TLS Redis (`rediss://`) for match event Pub/Sub and atomic chat rate limiting | Private (configured via env vars) |
| Primary AI Provider | **Google Gemini** | Cloud LLM invoked over HTTPS with `x-goog-api-key` header | External API |
| Secondary AI Provider | **Groq** | OpenAI-compatible cloud LLM configured as fallback for Ask the Match | External API |

> **Current deployment note:** Production currently runs **one** Render FastAPI backend service with both `DEMO_SIMULATOR_ENABLED=true` and `RUN_COMMENTARY_WORKER=true`. The backend code already uses Redis Pub/Sub and PostgreSQL advisory locks so it is designed to support multiple instances when scaled horizontally in the future (see Section 14).

---

## 4. Architecture Diagram

### Currently Implemented & Deployed Architecture

```mermaid
flowchart LR
    subgraph Client["User Devices"]
        Browser["Browser / Mobile Web"]
    end

    subgraph Vercel["Vercel"]
        NextJS["Next.js App Router UI\n(REST Client + useMatchSocket)"]
    end

    subgraph Render["Render — FastAPI Backend (Single Deployed Service)"]
        API["FastAPI REST API\n(auth, matches, predictions, chat, ask, admin)"]
        WS["Native WebSocket Hub\n(/ws?matchId=demo&since=N)"]
        Sim["Demo Cricket Simulator\n(2.5s loop + PG advisory lock)"]
        CommQ["Async Commentary Worker\n(in-process asyncio.Queue + DB poll)"]
        Mod["AI Moderation Service\n(+ local fallback)"]
        Ask["Ask the Match Service\n(6-step DB grounding)"]
    end

    subgraph Data["Managed Cloud Data Layer"]
        PG[("Neon PostgreSQL\n(users, matches, balls,\npredictions, chat_messages)")]
        Redis[("Upstash Redis (TLS)\n(Pub/Sub + Lua Rate Limit)")]
    end

    subgraph AI["External AI Providers"]
        Gemini["Google Gemini API\n(Primary · x-goog-api-key)"]
        Groq["Groq API\n(Secondary Fallback)"]
    end

    Browser -->|"HTTPS"| NextJS
    Browser -->|"HTTPS REST"| API
    Browser <-->|"WSS /ws"| WS

    API -->|"SQLAlchemy async"| PG
    API -->|"Lua 5 msgs / 10s"| Redis
    API -->|"Pre-persist check"| Mod
    API -->|"Verified facts"| Ask
    API -->|"Publish chat / admin ball"| Redis

    Sim -->|"Atomic seq + commit FIRST"| PG
    Sim -->|"Publish ball JSON"| Redis
    Sim -.->|"Non-blocking enqueue"| CommQ

    CommQ -->|"Read/Update pending balls"| PG
    CommQ -->|"Batched commentary"| Gemini
    CommQ -->|"Publish commentary update"| Redis

    Mod --> Gemini
    Ask --> Gemini
    Ask -.->|"Fallback on timeout/error"| Groq

    Redis -->|"Dedicated pubsub_client\n(socket_timeout=None)"| WS
    WS -->|"Gap replay (seq > since)"| PG
```

### Proposed Future Scaling Components *(Not Currently Deployed)*

```mermaid
flowchart LR
    LB["Load Balancer (ALB / Envoy)"] --> GW1["WS Gateway Replica #1"]
    LB --> GW2["WS Gateway Replica #2..N"]
    Leader["Single Leader Simulator"] --> PGPrimary[("PostgreSQL Primary\n+ PgBouncer")]
    Leader --> Bus["Redis Cluster / NATS / Kafka"]
    Bus --> GW1
    Bus --> GW2
    PGPrimary --> PGRead[("Read Replicas")]
    Cache[("Redis Scoreboard Cache")] --> APIPods["Stateless API Replicas"]
    JobQ["Durable Job Queue"] --> Workers["Dedicated AI Workers"]
```

---

## 5. Backend Architecture

The FastAPI backend lives in `backend/app/` and follows a layered modular layout:

- **Entry point (`backend/app/main.py`):** `create_app()` wires CORS middleware and eight routers (`health`, `auth`, `matches`, `predictions`, `chat`, `ask`, `admin`, `ws`). The `lifespan()` hook runs:
  1. SQLite table auto-creation (local/test convenience only; PostgreSQL uses Alembic).
  2. `await redis_manager.connect()`.
  3. `seed_admin_user(db)` (idempotent admin creation from env vars) and `ensure_demo_match(db)`.
  4. `commentary_service.start(AsyncSessionLocal)` when `RUN_COMMENTARY_WORKER=true`.
  5. `demo_simulator.start(AsyncSessionLocal)` when `DEMO_SIMULATOR_ENABLED=true`.
  6. Graceful shutdown of simulator, commentary worker, Pub/Sub listeners, Redis clients, and DB engine.
- **API routes (`backend/app/api/routes/`):**
  - `health.py`: `GET /api/health`
  - `auth.py`: `POST /api/auth/signup`, `POST /api/auth/login`, `GET /api/auth/me`
  - `matches.py`: `GET /api/matches`, `GET /api/matches/{id}`, `GET /api/matches/{id}/balls?since=N`
  - `predictions.py`: `POST /api/matches/{id}/predictions`, `GET /api/matches/{id}/predictions/me`, `GET /api/matches/{id}/leaderboard`
  - `chat.py`: `GET /api/matches/{id}/chat`, `POST /api/matches/{id}/chat`
  - `ask.py`: `POST /api/matches/{id}/ask`
  - `admin.py`: `POST /api/matches/{id}/simulate`, `GET /api/admin/status`
  - `ws.py`: `WS /ws?matchId=demo&since=0`
- **Business services (`backend/app/services/`):**
  - `auth_service.py`: Fan signup (always assigns `role="fan"`), bcrypt verification, JWT issuance, idempotent admin seeding.
  - `scoring_service.py`: Pure functions deriving official runs, wickets, legal balls, overs notation (`10.3`), run rate `(runs / legal_balls) * 6`, batting/bowling tables, prediction bucket scoring, and `ScoreboardSummary` directly from persisted `Ball` rows.
  - `ball_service.py`: Atomic sequence allocation (`SELECT ... FOR UPDATE` on PostgreSQL; per-event-loop `asyncio.Lock` in `backend/app/database/locks.py` on SQLite), **commit before publish**, automatic over-completion prediction scoring, and non-blocking commentary enqueueing.
  - `prediction_service.py`: Serialized over-lock check, DB-enforced uniqueness, over-completion scoring, and leaderboard aggregation.
  - `chat_service.py`: Rate limiting → pre-persist moderation → persistence → real-time Pub/Sub publish.
- **Database sessions (`backend/app/database/session.py`):** Creates an async SQLAlchemy engine (`pool_size=20`, `max_overflow=30`, `pool_pre_ping=True` on PostgreSQL) using `settings.async_database_url`, yielding scoped `AsyncSession` instances via `get_db()`.
- **Configuration normalization (`backend/app/core/config.py`):** `async_database_url` normalizes `postgres://` and `postgresql://` to `postgresql+asyncpg://`, converts `sslmode=` to `ssl=`, and strips `channel_binding` (which `asyncpg` rejects). `sync_database_url` derives `postgresql+psycopg://` for Alembic from `DATABASE_SYNC_URL` (or falls back to `DATABASE_URL` when unset/default SQLite).
- **Demo simulator (`backend/app/simulator/`):**
  - `cricket_engine.py`: Pure state-reconstruction engine generating realistic deliveries (`dot`, `single`, `double`, `triple`, `four`, `six`, `wide`, `noball`, `wicket`), strike rotation, and innings cycling (at 20 overs or 10 wickets). Validates forced outcomes for admin simulation (`422` on invalid values).
  - `demo_simulator.py`: Background runner acquiring PostgreSQL session-level advisory lock `pg_try_advisory_lock(74208192045)` (requiring a direct non-pooled Neon connection), observing an initial prediction window (`INITIAL_PREDICTION_WINDOW_SECONDS`), and ticking every `SIMULATOR_INTERVAL_SECONDS` (`2.5s`, capped under `2.9s`).
- **Background commentary worker (`backend/app/workers/commentary_worker.py` & `backend/app/ai/commentary_service.py`):** Runs in-process inside FastAPI by default (`RUN_COMMENTARY_WORKER=true`), or standalone via `python -m app.workers.commentary_worker` when separated in Docker Compose (`infra/docker-compose.yml`).

---

## 6. Database Architecture

Schema managed by **Alembic** (`backend/alembic/versions/0001_initial_schema.py`, verified at revision `0001_initial_schema (head)` on Neon PostgreSQL). `backend/alembic/env.py` uses `settings.sync_database_url` with `%` escaped as `%%` for safe URL-encoded passwords.

```mermaid
erDiagram
    USERS ||--o{ PREDICTIONS : submits
    USERS ||--o{ CHAT_MESSAGES : sends
    MATCHES ||--o{ BALLS : records
    MATCHES ||--o{ PREDICTIONS : scopes
    MATCHES ||--o{ CHAT_MESSAGES : hosts

    USERS {
        string id PK
        string name
        string email UK
        string password_hash
        string role
        datetime created_at
    }
    MATCHES {
        string id PK
        string title
        string team_a
        string team_b
        string status
        int current_innings
        int current_over
        int next_seq
        datetime created_at
    }
    BALLS {
        string id PK
        string match_id FK
        int seq
        int innings
        int over
        int ball_in_over
        string batter
        string bowler
        int runs_batter
        int runs_extras
        int total_runs
        string extra_type
        bool is_legal
        bool is_wicket
        string wicket_type
        text ai_commentary
        string commentary_status
        datetime created_at
    }
    PREDICTIONS {
        string id PK
        string user_id FK
        string match_id FK
        int innings
        int over
        string bucket
        int points
        int actual_runs
        datetime created_at
    }
    CHAT_MESSAGES {
        string id PK
        string user_id FK
        string match_id FK
        text text
        string moderation_status
        datetime created_at
    }
```

### Tables, Constraints & Indexes

| Table | Purpose | Key Constraints | Indexes |
|---|---|---|---|
| `users` | Fan & admin accounts | PK `id`; UNIQUE `email`; server-default `role="fan"` | `ix_users_email`, `ix_users_role` |
| `matches` | Match state & atomic `next_seq` counter | PK `id` (`"demo"`) | Primary key lookup |
| `balls` | Append-only delivery ledger & AI commentary | PK `id`; FK `match_id → matches.id` (`ON DELETE CASCADE`); **`uq_balls_match_seq`** (`UNIQUE(match_id, seq)`) | `ix_balls_match_id`, `ix_balls_match_seq`, `ix_balls_match_innings_over`, `ix_balls_commentary_status` |
| `predictions` | Fan run-bucket predictions per over | PK `id`; FKs `user_id`, `match_id` (`CASCADE`); **`uq_predictions_user_match_innings_over`** (`UNIQUE(user_id, match_id, innings, over)`) | `ix_predictions_user_id`, `ix_predictions_match_id`, `ix_predictions_match_innings_over` |
| `chat_messages` | Approved fan chat history (rejected abuse is never stored) | PK `id`; FKs `user_id`, `match_id` (`CASCADE`) | `ix_chat_messages_user_id`, `ix_chat_messages_match_id`, `ix_chat_messages_match_created` |

### Sequence Allocation
`matches.next_seq` is globally monotonic per match (even across innings cycles). `ball_service.py` locks the `matches` row (`SELECT ... FOR UPDATE` on PostgreSQL), inserts the `Ball` row with `allocated_seq`, increments `next_seq` atomically, **commits**, and *only then* publishes to Redis Pub/Sub. Restarts never lose or reuse sequence numbers.

---

## 7. Real-Time WebSocket Architecture

- **Endpoint:** `WS /ws?matchId=demo&since=N` (`backend/app/api/routes/ws.py`).
- **Redis Pub/Sub channel:** `krikbuzz:match:{match_id}:events` (`backend/app/websocket/pubsub.py`).
- **Dedicated Redis connections (`backend/app/core/redis_client.py`):**
  - Command client (`socket_connect_timeout=2`, `socket_timeout=2`, `health_check_interval=30`) for `PING`, `PUBLISH`, and Lua rate-limiting.
  - Dedicated Pub/Sub client (`socket_connect_timeout=5`, `socket_timeout=None`, `socket_keepalive=True`, `health_check_interval=30`) so quiet WebSocket channels never time out after 2 seconds.
- **Broadcast event types:** `ball`, `commentary`, `chat`, `leaderboard_update`, and `pong` (client sends `"ping"` every 20s).
- **Frontend hook (`frontend/hooks/useMatchSocket.ts`):** Tracks `lastSeqRef`, resets on `matchId` change, reconnects with exponential backoff (capped at 5s) passing `?since=${lastSeq}`, and deduplicates incoming `ball` events (`seq <= lastSeqRef.current`).

### Race-Safe Reconnect Replay Algorithm (`backend/app/websocket/manager.py`)

A naive *"query DB first, then subscribe"* implementation creates a race window where deliveries committed between the query and subscription are lost. Krikbuzz Live enforces this sequence:

1. **Subscribe FIRST:** `queue = await event_pubsub.subscribe(match_id)` creates a bounded `asyncio.Queue(maxsize=500)` and awaits the Redis subscription readiness `asyncio.Event`. *(Note: the event currently fires right after `await pubsub.subscribe(channel)`; waiting on the server's `subscribe` ack frame is a minor future refinement.)*
2. **Buffer live events:** Any events published during the database read accumulate automatically inside `queue`.
3. **Replay missed balls from DB:** Query `balls` where `match_id == ? AND seq > since ORDER BY seq ASC`.
4. **Emit in ascending order:** Send each missed ball JSON payload and update `last_sent_seq = ball.seq`.
5. **Drain buffer with dedup & gap recovery:** Drain `queue` via `_send_if_new()`:
   - Drop duplicate balls where `seq <= last_sent_seq`.
   - If a live/buffered ball jumps ahead (`seq > last_sent_seq + 1`), query and emit the missing range `(last_sent_seq, seq)` from the DB in ascending order first.
6. **Stream live events:** Continuously forward new events until disconnect, cancelling helper tasks and unsubscribing in `finally`.

---

## 8. AI Architecture

All three AI features share a configurable adapter (`backend/app/ai/provider.py`) supporting `gemini`, `groq`, and `mock` via `AI_PROVIDER`. Both `GeminiProvider` and `GroqProvider` wrap `httpx.TimeoutException` and `httpx.RequestError` into `AIProviderError` and sanitize error messages before logging or raising.

### A. AI Ball-by-Ball Commentary (`backend/app/ai/commentary_service.py`)
- **Non-blocking design:** `ball_service.py` calls `commentary_service.enqueue(match_id, seq)` using `put_nowait()` *after* committing and publishing the ball. AI latency, `429`, or `503` outages **never** delay live ball delivery.
- **Batching & prioritization:** Collects up to `AI_COMMENTARY_BATCH_SIZE` (`4`) balls over `AI_COMMENTARY_FLUSH_SECONDS` (`3.0s`) into a single JSON-array prompt mapped by `seq`. When polling DB for pending balls, orders by `Ball.seq.desc()` so live viewers get commentary on the newest deliveries first.
- **Failure & backoff policy:** On `AIProviderError` (e.g., `429`, `503`, timeout, malformed JSON), jobs stay `commentary_status="pending"` in PostgreSQL (never falsely marked `done`), `failed_count` increments, and the worker backs off (`10s` on `429`, `5s` on other errors).
- **Live push:** Once saved to DB, publishes `{"type": "commentary", "seq": ..., "ai_commentary": ..., "commentary_status": "done"}` over Redis Pub/Sub.
- **Current scope note:** Unlike Ask the Match, commentary currently retries the primary configured provider with backoff rather than switching to the secondary provider on `429`/`503`.

### B. Ask the Match — `Krikbuzz AI` (`backend/app/ai/ask_service.py`)
Preserves `POST /api/matches/{id}/ask` → `{"answer": "..."}` using a strict **6-step DB-grounded pipeline**:
1. **Classify intent before DB/LLM (`classify_question`):** Detects `prompt_injection`, `out_of_scope` (coding, trivia, politics, finance, etc.), `unavailable_info` (ball speed, injuries, weather, historical records, future winners), `ambiguous` queries (e.g., *"How is he doing?"*), or valid `match_query`.
2. **Read-only ORM retrieval:** Fetches `Match` and `Ball` rows via predefined SQLAlchemy queries (never dynamic SQL).
3. **Construct verified facts (`build_verified_facts`):** Uses `scoring_service.py` to compute totals, CRR, overs, fours, sixes, extras/wides/no-balls, batting/bowling rankings, previous completed over, and recent deliveries.
4. **Slice relevant facts (`_select_relevant_facts`):** Sends only the minimal JSON facts needed for the question, wrapping user text inside `<user_question>...</user_question>`.
5. **Generate with fallback:** Calls the primary provider (`gemini`), falls back to the secondary configured provider (`groq`) on `AIProviderError` (including timeouts), and falls back to the deterministic DB-computed answer if both fail or `AI_PROVIDER=mock`.
6. **Validate & sanitize:** Verifies every numerical claim in the LLM output exists in the retrieved facts (`_is_answer_grounded`); rejects ungrounded numbers back to the deterministic answer, and runs `_sanitize_outgoing()` to block secret leaks.

### C. Fan Chat Moderation (`backend/app/ai/moderation_service.py`)
- Executes **before** persisting or broadcasting any chat message.
- Sends a short structured prompt requesting `{"allowed": true|false, "reason": "..."}` (explicitly parsing string booleans such as `"false"`).
- Allows normal cricket banter while blocking harassment, threats, slurs, profanity, and spam.
- Uses a conservative regex-based local fallback (`source="local_fallback"`) when `AI_PROVIDER=mock` or when the provider times out or errors.

---

## 9. Predictions and Leaderboard

Implemented in `backend/app/services/prediction_service.py` and `backend/app/services/scoring_service.py`:

- **Buckets:** `"0-5"`, `"6-10"`, `"11+"` (validated via Pydantic `Literal`).
- **Timing & atomic locking:**
  - Fans predict total runs (batter runs + extras) for an upcoming over before its first delivery.
  - `submit_prediction()` locks the parent `Match` row (`SELECT ... FOR UPDATE` on PostgreSQL; shared per-event-loop `asyncio.Lock` on SQLite), rejects past/completed innings or overs (`409`), and rejects if any `Ball` row already exists for `(match_id, innings, over)` (`409`).
  - Database constraint `uq_predictions_user_match_innings_over` guarantees at most **one prediction per user per over** even under concurrent bursts.
- **Scoring on over completion:** When the 6th legal ball (or 10th wicket) finishes an over, `score_completed_over()` sums `Ball.total_runs` (including extras) for that over, locks unscored `Prediction` rows (`FOR UPDATE` on PostgreSQL), and awards:
  - **Exact bucket match:** `10` points
  - **Adjacent bucket match** (`0-5` ↔ `6-10`, `6-10` ↔ `11+`): `3` points
  - **Otherwise:** `0` points
  - Broadcasts `{"type": "leaderboard_update", ...}` so connected frontends refresh live.
- **Leaderboard (`GET /api/matches/{id}/leaderboard`):** Aggregates `SUM(points)`, count of exact hits (`points == 10`), and total picks per user via SQL `GROUP BY`, ordered by points desc, exact hits desc, name asc.

---

## 10. Chat Architecture

Implemented in `backend/app/services/chat_service.py` and `backend/app/api/routes/chat.py`:

1. **Authentication:** `POST /api/matches/{id}/chat` requires a valid JWT bearer token (`get_current_user`).
2. **Atomic Redis sliding-window rate limiting:** Executes a single Redis Lua script (`EVALSHA`/`EVAL` with `ZREMRANGEBYSCORE`, `ZCARD`, conditional `ZADD`, and `EXPIRE`) keyed by `krikbuzz:ratelimit:chat:{match_id}:{user_id}`. Enforces **max 5 messages per 10 seconds per user per match**, returning HTTP **`429 Too Many Requests`** when exceeded. In development/test without Redis, falls back to an in-memory deque window.
3. **Pre-persist AI moderation:** Calls `moderate_chat_message()` before any database write. Rejected abusive content returns HTTP **`422`**, is **never stored** in `chat_messages`, and is **never broadcast**.
4. **Persist & broadcast:** Approved messages are saved with `moderation_status="approved"` and published via `event_pubsub.publish()` as `{"type": "chat", "message": {...}}` for real-time delivery.
5. **History for reconnects:** `GET /api/matches/{id}/chat?limit=50` returns recent approved messages in chronological order.

---

## 11. Security Architecture

- **Password hashing:** `bcrypt` with per-password random salt (`backend/app/core/security.py`). Plaintext passwords are never stored or returned.
- **JWT bearer authentication:** HS256 signed tokens (`PyJWT`) validated on protected routes via `get_current_user`.
- **Server-side role enforcement:** `signup_fan()` hardcodes `role="fan"` (ignoring any client-supplied `role`). Admin routes (`/api/matches/{id}/simulate`, `/api/admin/status`) require `require_admin` and return HTTP `403` to fans and `401` to unauthenticated callers.
- **Gemini header authentication:** `GeminiProvider` sends the API key in the **`x-goog-api-key`** HTTP header (never in the `?key=` URL query string), preventing key leakage in `httpx` and Render request logs.
- **Redis credential redaction:** `redis_manager.connect()` logs only `"Connected to Redis successfully."`. `sanitize_redis_error()` masks `redis://` / `rediss://` URLs and `://user:pass@` credentials in all error logs.
- **AI provider error & output sanitization:** `_sanitize_provider_error()` redacts `?key=`, `x-goog-api-key`, `Bearer`, `AIza...`, and `gsk_...` tokens. `_sanitize_outgoing()` blocks secret patterns in Krikbuzz AI answers.
- **Prompt-injection protection:** Untrusted input is classified before LLM calls and fenced in `<user_question>...</user_question>`; read-only ORM queries eliminate SQL injection from natural-language questions.
- **Secret management:** `.env`, `backend/.env`, `frontend/.env.local`, and `/render.backend.env` are excluded via `.gitignore`. Only public URLs use `NEXT_PUBLIC_*`.
- **CORS:** Configured via `CORS_ORIGINS` (`CORSMiddleware` in `backend/app/main.py`) to allow the deployed Vercel origin over HTTPS.
- **Production Redis degraded policy:** When `APP_ENV=production` and Redis is unavailable, `redis_manager` sets `is_degraded=True` and logs explicit `ERROR` messages instead of silently claiming cross-instance Pub/Sub is active.
- **Known security notes to harden further:** `localStorage` JWT storage (consider `HttpOnly` `SameSite` cookies for stricter XSS resistance), adding rate limits to `/api/auth/login` and `/api/matches/{id}/ask`, and the transitive `postcss <=8.5.22` audit warning inside `next@15.5.31` (fixed only by upgrading to Next.js 16).

---

## 12. Deployment and Environment Configuration

### Platform Responsibilities
- **Vercel:** Builds and serves `frontend/` (`npm run build` / `npm start`) over HTTPS. `NEXT_PUBLIC_*` vars are baked at build time.
- **Render:** Builds and runs `backend/` (`uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`), exposing HTTPS and WSS; Health Check Path should be set to `/api/health`.
- **Neon:** Hosts PostgreSQL (`0001_initial_schema`). Run `alembic upgrade head` against the **direct** (non-`-pooler`) hostname.
- **Upstash:** Hosts TLS Redis (`rediss://`) for Pub/Sub and atomic chat rate limiting.

### Environment Variable Names *(No Values Shown)*

**Backend (Render):**
- App & CORS: `APP_ENV`, `LOG_LEVEL`, `CORS_ORIGINS` (set to the exact Vercel HTTPS origin without trailing slash)
- Database: `DATABASE_URL`, `DATABASE_SYNC_URL` *(optional — auto-derived from `DATABASE_URL`)*
- Redis: `REDIS_URL` (`rediss://` TLS TCP URL)
- Auth & Admin seed: `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_EXPIRE_MINUTES`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`
- Simulator & Worker: `DEMO_SIMULATOR_ENABLED`, `DEMO_MATCH_ID`, `SIMULATOR_INTERVAL_SECONDS`, `INITIAL_PREDICTION_WINDOW_SECONDS`, `OVERS_PER_INNINGS`, `RUN_COMMENTARY_WORKER`
- AI Providers: `AI_PROVIDER`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GROQ_API_KEY`, `GROQ_MODEL`, `AI_TIMEOUT_SECONDS`, `AI_COMMENTARY_BATCH_SIZE`, `AI_COMMENTARY_FLUSH_SECONDS`

**Frontend (Vercel):**
- `NEXT_PUBLIC_API_BASE_URL` (HTTPS backend base URL, no trailing slash)
- `NEXT_PUBLIC_WS_BASE_URL` (WSS backend base URL, e.g. `wss://...`, no trailing slash)
- `NEXT_PUBLIC_SPLINE_SCENE_URL` *(optional)*

---

## 13. Testing and Reliability

### Automated Backend Test Suite (`49 passed` in `pytest -v`)
All automated tests live in `backend/tests/` and run against isolated temporary SQLite databases with mocked Redis/AI transports where noted:

| Test File | Coverage |
|---|---|
| `test_auth.py` | Health check, fan signup role enforcement, duplicate signup (`409`), login/invalid login (`401`), fan `403` vs. admin `200` on simulation |
| `test_scoring_and_balls.py` | Overs notation (`10.3`), run rate, monotonic `seq`, illegal deliveries (wides/no-balls), `GET /balls?since=N` ascending order |
| `test_websocket_replay.py` | Reconnect replay in order before live ball delivery, required payload schema |
| `test_predictions.py` | Duplicate rejection (`409`), over-start locking, exact `+10` / adjacent `+3` / `0` scoring, leaderboard ranking |
| `test_chat_and_ai.py` | Chat `5/10s` rate limit (`429`), abusive chat `422` not persisted, grounded Ask the Match & unknown-player refusal, slow AI (`2.5s`) non-blocking commentary, failed commentary stays `pending` |
| `test_audit_races.py` | 5-way concurrent duplicate predictions (`[201, 409×4]`), prediction-vs-simulator lock invariant, extras in over scoring + innings cycling global `seq`, 10-way concurrent chat burst (`5×201, 5×429`), WS gap recovery & dedup, invalid simulate outcome (`422`), string `"false"` moderation parsing, malformed commentary JSON, hallucinated number rejection & completed-over selection |
| `test_krikbuzz_ai_guardrails.py` | 12 required Krikbuzz AI guardrail cases (DB stats, out-of-scope refusals, prompt injection, speed/future refusals, ambiguity clarification, provider fallback, live scoreboard during AI failure) + secret-leak redaction |
| `test_redis_security_and_pubsub.py` | URL/password log redaction, command (`2s`) vs. Pub/Sub (`None`) timeouts, production degraded `ERROR` policy, `>2s` quiet Pub/Sub channel survival |
| `test_provider_timeouts_and_fallbacks.py` | `httpx.ReadTimeout`/`ConnectError` wrapping to `AIProviderError`, key/Bearer redaction, Ask fallback on timeout, commentary/moderation survival on timeout, `x-goog-api-key` header check (no `?key=` in URL or logs) |

### Live / Integration Verifications Performed
- **Local 50-client WebSocket load test (`scripts/load_test_ws.py`):** Executed against a **local single-process uvicorn instance** (SQLite + in-memory Pub/Sub fallback, **not** against the deployed Render service): `50` clients, `16` unique balls, `0` errors, `0` missing, `0` duplicates, `0` out-of-order, `115.21 ms` avg spread, `164.64 ms` max spread.
- **Real Neon PostgreSQL verification:** Verified async SQLAlchemy `SELECT 1` (`PostgreSQL 18.7`) and `alembic upgrade head` → `0001_initial_schema (head)` with all `6` tables (`users`, `matches`, `balls`, `predictions`, `chat_messages`, `alembic_version`).
- **Real Upstash Redis TLS verification:** Verified `rediss://` `PING` → `PONG`, `subscribe` ack, `PUBLISH` (`subscribers_notified=1`), and exact message receipt.
- **Real Gemini header-auth verification:** Verified `gemini-3.5-flash-lite` over `x-goog-api-key` locally (`4.48s`, `'Krikbuzz AI ready'`) and observed `200 OK` commentary requests in Render logs with zero `?key=` exposure (plus graceful `503` backoff leaving jobs `pending`).
- **Frontend build verification:** `tsc --noEmit` (0 errors) and `next build` (`Next.js 15.5.31`, all 6 routes compiled cleanly).
- **Not yet run against deployed Render:** A production 50-client load test against `wss://krikbuzz-backend-58lw.onrender.com` has **not** been executed.

---

## 14. Scalability and Future Improvements

*Everything in this section represents **proposed future architecture**, not currently deployed capacity.*

A single Render backend instance is not designed to hold **100,000 concurrent WebSocket fans**. Scaling to that tier would require:

1. **Multiple WebSocket Gateway Instances:** Deploy N stateless FastAPI WebSocket pods behind an L4/L7 load balancer (ALB / Envoy / HAProxy) with tuned file-descriptor limits (`ulimit -n`) and epoll settings.
2. **Higher-Throughput Event Bus:** Upgrade single-database Redis Pub/Sub to Redis Cluster sharded pub/sub, NATS JetStream, or Kafka/Redpanda partitioned by `match_id` so one delivery publish fans out cleanly across all gateway pods.
3. **Horizontal API Scaling with Single Leader Simulator:** Keep `DEMO_SIMULATOR_ENABLED=true` only under PostgreSQL advisory locking (or a dedicated leader service) while scaling REST/WS pods horizontally with `DEMO_SIMULATOR_ENABLED=false`.
4. **Database Connection Pooling & Read Replicas:** Use Neon's pooled (`-pooler`) endpoint or PgBouncer transaction pooling for high-concurrency REST reads/writes, while keeping a **direct** connection for Alembic migrations and any session-level advisory locks (or switching the leader lock to a Redis lease / transaction-scoped lock). Route analytics and `Ask the Match` reads to read replicas.
5. **Redis Scoreboard Caching:** Cache the derived `ScoreboardSummary` JSON in Redis (invalidated/updated on each committed ball) so 100k initial page loads avoid hitting PostgreSQL directly.
6. **Backpressure Management:** Keep bounded per-client queues and shed non-critical frames (or disconnect stalled clients cleanly so they recover via `?since=N` replay) rather than exhausting gateway RAM; keep ball payloads compact.
7. **Durable Background Job Queues:** Replace the in-process `asyncio.Queue` in `commentary_service.py` with a durable queue (Upstash QStash, Redis Streams consumer groups, or Celery/ARQ) so multiple dedicated AI workers scale independently from web traffic.
8. **Additional hardening:** Switch JWT storage to `HttpOnly` `SameSite` cookies, add Redis rate limiting to `/api/auth/login` and `/api/matches/{id}/ask`, add secondary-provider failover to `commentary_service.py`, and await Redis's `subscribe` ack frame before marking `EventPubSub` listeners ready.
