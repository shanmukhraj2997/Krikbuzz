# Krikbuzz Live — Architecture Guide

## System Overview
Krikbuzz Live separates **low-latency score delivery** from **asynchronous AI enrichment** and **durable persistence**.

```mermaid
flowchart LR
    Sim["Demo Simulator\n(Leader Lock / 2.5s tick)"] -->|"Atomic seq + commit"| DB[("PostgreSQL")]
    Sim -->|"Publish ball JSON"| PubSub["Redis Pub/Sub"]
    Sim -.->|"Non-blocking enqueue"| Q["AI Commentary Queue\n(Batched + Retry/Backoff)"]
    Q --> AI["AI Adapter\n(Gemini / Groq / Mock)"]
    Q -->|"Save commentary"| DB
    Q -->|"Publish update"| PubSub

    PubSub --> Hub1["FastAPI WS Gateway #1"]
    PubSub --> Hub2["FastAPI WS Gateway #2"]
    Hub1 --> Fans["Fans (Browser / Mobile)"]
    Hub2 --> Fans

    Fans -->|"Predictions / Chat / Ask"| API["FastAPI REST API"]
    API -->|"Rate limit (5 / 10s)"| Redis[("Redis")]
    API -->|"Grounded Facts / Moderation"| AI
    API --> DB
```

## Race-Safe WebSocket Reconnect Replay
A naive implementation that runs `SELECT * FROM balls WHERE seq > since` and *then* subscribes to Pub/Sub has a race window: a ball committed between the query and subscribe is permanently missed.

Krikbuzz Live solves this in `backend/app/websocket/manager.py`:
1. **Subscribe FIRST** to the live match channel (`krikbuzz:match:{id}:events`).
2. Incoming live events automatically buffer into the client's bounded `asyncio.Queue`.
3. Query the database for all persisted balls with `seq > since` ordered ascending.
4. Send every missed ball to the client, updating `last_sent_seq`.
5. Drain the buffered queue, ignoring any ball with `seq <= last_sent_seq`.
6. Stream subsequent live events continuously.

## Scaling to 100,000 Concurrent Fans
A single local dev server is not meant to hold 100,000 concurrent sockets. To reach that scale with this architecture:
- **Horizontal WebSocket Gateways:** Run N stateless FastAPI WS pods behind a Layer-4/7 load balancer (ALB / Envoy / HAProxy) with high `ulimit -n` and epoll tuning. At ~10k idle sockets/pod, 10–15 pods serve 100k fans.
- **Single Authoritative Simulator:** Only one leader executes the ball generator using PostgreSQL advisory locks (`pg_try_advisory_lock`). Additional API pods never duplicate deliveries.
- **Pub/Sub Fan-Out:** Replace single-node Redis Pub/Sub with Redis Cluster sharded pub/sub, NATS JetStream, or Kafka/Redpanda partitioned by `match_id` so one ball publish fans out efficiently to every gateway pod.
- **Scoreboard Read Caching:** Cache the derived scoreboard JSON in Redis (updated on each committed ball) so 100k page loads never hit PostgreSQL directly.
- **Database Protection:** PgBouncer transaction pooling, composite indexes (`match_id, seq`), and read replicas for historical queries and `Ask the Match` analytics.
- **Backpressure & Compact Payloads:** Bounded per-client queues drop stale commentary/chat frames if a slow client stalls rather than exhausting gateway RAM; keep ball payloads compact (~250 bytes JSON).
