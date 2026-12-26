# Krikbuzz Live — API Reference

Base URL (local): `http://localhost:8000`  
WebSocket URL (local): `ws://localhost:8000/ws?matchId=demo&since=0`

## Health
- `GET /api/health` → `200 {"status": "ok"}`

## Authentication
- `POST /api/auth/signup`
  - Body: `{"email": "fan@example.com", "password": "password123", "name": "Cricket Fan"}`
  - Always creates a `fan` user (any supplied `role` field is ignored).
  - Response: `201 {"token": "<jwt>", "user": {"id", "name", "email", "role"}}`
- `POST /api/auth/login`
  - Body: `{"email": "fan@example.com", "password": "password123"}`
  - Response: `200 {"token": "<jwt>", "user": {...}}` (`401` on invalid credentials)
- `GET /api/auth/me` *(Bearer token)* → `200 UserPublic`

## Matches & Scoreboard
- `GET /api/matches` → `200 {"matches": [ScoreboardSummary, ...]}`
- `GET /api/matches/{id}` → `200 ScoreboardSummary`
- `GET /api/matches/{id}/balls?since=20` → `200 {"balls": [BallOut, ...]}` (ascending `seq > since`)

## Predictions & Leaderboard
- `POST /api/matches/{id}/predictions` *(Bearer token)*
  - Body: `{"innings": 1, "over": 3, "bucket": "6-10"}` (`"0-5" | "6-10" | "11+"`)
  - Locked with `409 Conflict` if any delivery already exists for `(match_id, innings, over)` or if the user already predicted that over.
  - Scoring: exact bucket `+10`, adjacent bucket `+3`, otherwise `0`.
- `GET /api/matches/{id}/predictions/me` *(Bearer token)* → `200 {"predictions": [...]}`
- `GET /api/matches/{id}/leaderboard` → `200 {"leaderboard": [{rank, user_id, name, points, correct_predictions, total_predictions}]}`

## Fan Chat
- `GET /api/matches/{id}/chat?limit=50` → `200 {"messages": [...]}`
- `POST /api/matches/{id}/chat` *(Bearer token)*
  - Body: `{"text": "What a brilliant six!"}`
  - Rate limited via Redis: max **5 messages / 10 seconds** per user per match → `429 Too Many Requests`.
  - AI moderated **before** storing or broadcasting → abusive messages rejected with `422`.

## Krikbuzz AI — Ask the Match
- `POST /api/matches/{id}/ask`
  - Body: `{"question": "Who is the top scorer?"}`
  - Response: `200 {"answer": "..."}`
  - Answers exclusively from verified PostgreSQL facts; refuses unsupported/external questions honestly.

## Admin *(Server-enforced `role=admin`; fans receive `403`)*
- `POST /api/matches/{id}/simulate`
  - Optional body: `{"outcome": "four"}` (`dot|single|double|triple|four|six|wide|noball|wicket`)
  - Generates, commits, and publishes the next ball immediately.
- `GET /api/admin/status`
  - Returns simulator status, advisory lock state, commentary queue metrics, DB/Redis status, active WS count, and recent deliveries.

## WebSocket Events (`/ws?matchId=demo&since=N`)
- **Ball:** `{"type":"ball","seq":11,"innings":1,"over":2,"ball_in_over":1,"runs_batter":4,"runs_extras":0,"total_runs":4,"is_legal":true,"is_wicket":false,"batter":"...","bowler":"...","ai_commentary":null}`
- **Commentary Update:** `{"type":"commentary","seq":11,"ai_commentary":"...","commentary_status":"done"}`
- **Chat Message:** `{"type":"chat","message":{...}}`
- **Leaderboard Update:** `{"type":"leaderboard_update","innings":1,"over":1,"scored_predictions":3}`
