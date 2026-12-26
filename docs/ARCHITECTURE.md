# Krikbuzz Live — Architecture Guide

> For the full 14-section system architecture covering deployment, database schema, AI guardrails, security, and testing, see the root [ARCHITECTURE.md](../ARCHITECTURE.md).

## System Overview
Krikbuzz Live separates **low-latency score delivery** from **asynchronous AI enrichment** and **durable persistence**.

### Current Single-Service Deployment (Vercel + Render + Neon + Upstash)
```mermaid
flowchart LR
    Sim["Demo Simulator\n(Leader Lock / 2.5s tick)"] -->|"Atomic seq + commit"| DB[("Neon PostgreSQL")]
    Sim -->|"Publish ball JSON"| PubSub["Upstash Redis Pub/Sub\n(TLS rediss://)"]
    Sim -.->|"Non-blocking enqueue"| Q["Async AI Commentary Worker\n(In-process / Optional Standalone)"]
    Q --> AI["AI Adapter\n(Gemini primary / Groq secondary)"]
    Q -->|"Save commentary"| DB
    Q -->|"Publish update"| PubSub

    PubSub --> Hub["FastAPI Backend (Render)\n(REST API + WebSocket Hub)"]
    Hub <--> Fans["Fans (Vercel Next.js UI)"]
    Hub -->|"Lua rate limit (5 / 10s)"| PubSub
    Hub -->|"Grounded Facts / Moderation"| AI
    Hub --> DB
```

## Race-Safe WebSocket Reconnect Replay
A naive implementation that runs `SELECT * FROM balls WHERE seq > since` and *then* subscribes to Pub/Sub has a race window: a ball committed between the query and subscribe is permanently missed.

Krikbuzz Live solves this in `backend/app/websocket/manager.py`:
1. **Subscribe FIRST** to the live match channel (`krikbuzz:match:{id}:events`) using the dedicated long-lived Redis `pubsub_client` (`socket_timeout=None`).
2. Incoming live events automatically buffer into the client's bounded `asyncio.Queue(maxsize=500)`.
3. Query the database for all persisted balls with `seq > since` ordered ascending.
4. Send every missed ball to the client, updating `last_sent_seq`.
5. Drain the buffered queue, ignoring duplicates (`seq <= last_sent_seq`) and backfilling any skipped sequence range (`seq > last_sent_seq + 1`) from the database.
6. Stream subsequent live events continuously.

## Proposed Future Scaling Architecture *(Not Currently Deployed)*
The currently deployed Render service runs **one** backend instance. It has **not** been deployed as multi-gateway replicas or load-tested at 100,000 concurrent fans. Reaching that scale would require:
- **Horizontal WebSocket Gateways:** Run N stateless FastAPI WS pods behind a Layer-4/7 load balancer (ALB / Envoy / HAProxy) with tuned `ulimit -n` and epoll settings.
- **Single Authoritative Simulator:** Only one leader executes the ball generator using PostgreSQL advisory locks (`pg_try_advisory_lock`). Additional API pods never duplicate deliveries.
- **Pub/Sub Fan-Out:** Upgrade single-database Redis Pub/Sub to Redis Cluster sharded pub/sub, NATS JetStream, or Kafka/Redpanda partitioned by `match_id`.
- **Scoreboard Read Caching:** Cache derived scoreboard JSON in Redis (updated on each committed ball) so high-concurrency page loads avoid hitting PostgreSQL directly.
- **Database Protection:** Use Neon's pooled (`-pooler`) endpoint or PgBouncer transaction pooling for API traffic, direct connections for Alembic/session locks, composite indexes (`match_id, seq`), and read replicas for analytics/`Ask the Match`.
- **Durable Queues & Backpressure:** Move commentary processing to a durable queue (Redis Streams / QStash) and keep bounded per-client queues to protect gateway memory.
