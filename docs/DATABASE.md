# Krikbuzz Live — Database Schema

## Entity-Relationship Diagram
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
        int seq "UNIQUE(match_id, seq)"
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

## Key Integrity Constraints
1. `uq_balls_match_seq`: guarantees monotonically unique delivery sequence numbers within each match.
2. `uq_predictions_user_match_innings_over`: enforces at the database layer that a fan can submit at most **one** prediction per over.
3. **Atomic Sequence Allocation:** `record_next_simulated_ball()` locks the `matches` row (`SELECT ... FOR UPDATE` on PostgreSQL) and increments `next_seq` in the same transaction that inserts the `Ball` row — committed *before* publishing to WebSockets.
4. **Indexes:** `(match_id, seq)` accelerates reconnect replay (`WHERE match_id = ? AND seq > ? ORDER BY seq ASC`). `(match_id, innings, over)` makes prediction lock checks and over-total scoring O(log N). `(commentary_status)` keeps the async commentary worker fast.
