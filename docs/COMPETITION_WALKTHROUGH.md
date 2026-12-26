# Krikbuzz Live — Competition Walkthrough Guide

Use this plain-English cheat sheet to explain every part of Krikbuzz Live confidently during judging.

## 1. The 30-Second Pitch
> "Krikbuzz Live is a real-time, AI-powered cricket match centre. An always-live simulator writes every delivery atomically to PostgreSQL, fans receive updates over WebSockets with gap-free reconnect replay, and three decoupled AI services power batched commentary, grounded Q&A, and chat moderation—without ever slowing down or hallucinating the live score."

## 2. Five Technical Highlights Judges Love
1. **Atomic Sequence Numbers & Commit-Before-Publish:** Every delivery locks the match row, grabs the next integer `seq`, writes the `Ball` row, commits to the DB, and *only then* publishes to Redis Pub/Sub. No phantom balls, no duplicate sequences.
2. **Race-Free Reconnect Replay (`/ws?since=N`):** We *subscribe* to live events first (buffering them in memory), then query PostgreSQL for `seq > since`, replay missed balls in ascending order, drain the buffer while ignoring duplicates, and switch seamlessly to live streaming.
3. **Decoupled AI Commentary Queue:** Commentary runs in an async background worker that batches deliveries and handles `429` rate limits with backoff. Even if Gemini/Groq goes down completely, live scores keep streaming every 2.5 seconds and pending commentary jobs stay safely queued in the DB.
4. **Anti-Hallucination `Ask the Match`:** We never ask the LLM to recall cricket stats. Python aggregates the exact numbers from PostgreSQL into a JSON facts object, passes only those facts to the model, and validates every numeric claim in the output against the verified facts. External questions (weather, career records) return an honest refusal.
5. **Server-Enforced Security:** Signup *always* assigns `role=fan`, passwords are bcrypt-hashed, admin simulation checks JWT + server role (`403` for fans), predictions lock via DB constraints, chat rate limits in Redis (`429` above 5 msgs/10s), and abusive messages are rejected (`422`) before storing or broadcasting.

## 3. Quick Live Demo Script (2 Minutes)
1. Open `/match/demo` — show the **Stadium Night** scoreboard updating automatically every 2.5 seconds.
2. Show the **Last 6** balls and **Ball-by-Ball Commentary** flashing on boundaries/wickets.
3. Open **Predictions**, pick a bucket for the next over, click **Lock**, and show the locked state + leaderboard updating when the over finishes.
4. Open **Fan Chat**, send a normal cheer, then try spamming >5 messages (`429` feedback) or an abusive message (`422` moderation rejection).
5. Ask **Krikbuzz AI**: *"Who is the top scorer?"* (verified DB answer) then *"What is tomorrow's weather?"* (honest refusal).
6. Log in as Admin (`admin@krikbuzz.app`), open `/admin`, show telemetry (simulator lock, AI queue, active WS count), and trigger a manual **SIX** or **WICKET** delivery!

## 4. Tough Judge Questions & Crisp Answers
- **Why not calculate the score in React?** Because multiple clients could drift. The backend derives every scoreboard total strictly from persisted `Ball` rows.
- **What if two backend servers run at once?** PostgreSQL advisory locks (`pg_try_advisory_lock`) ensure only *one* simulator generates balls, while Redis Pub/Sub fans them out to *both* WebSocket gateways.
- **What if free-tier AI hits 429?** The commentary worker batches multiple balls into one prompt, retries with backoff, and keeps un-enriched balls as `pending`—never blocking the simulator or faking AI output.
- **How would you handle 100k fans?** See `docs/ARCHITECTURE.md`: stateless horizontal WS gateways, single leader simulator, Redis Cluster/NATS fan-out, cached scoreboard snapshot, and PgBouncer pooling.
