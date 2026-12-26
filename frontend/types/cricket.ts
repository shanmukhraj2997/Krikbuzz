export interface User {
  id: string;
  name: string;
  email: string;
  role: "fan" | "admin" | string;
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface BallEvent {
  type: "ball";
  seq: number;
  innings: number;
  over: number;
  ball_in_over: number;
  runs_batter: number;
  runs_extras: number;
  total_runs: number;
  extra_type?: string | null;
  is_legal: boolean;
  is_wicket: boolean;
  wicket_type?: string | null;
  batter: string;
  bowler: string;
  ai_commentary: string | null;
  commentary_status?: "pending" | "processing" | "done" | "failed" | string;
  created_at?: string | null;
}

export interface ScoreboardSummary {
  id: string;
  title: string;
  team_a: string;
  team_b: string;
  batting_team: string;
  bowling_team: string;
  status: string;
  current_innings: number;
  current_over: number;
  next_seq: number;
  runs: number;
  wickets: number;
  legal_balls: number;
  overs: string;
  run_rate: number;
  current_batter: string | null;
  non_striker: string | null;
  current_bowler: string | null;
  target: number | null;
  prediction_innings: number;
  prediction_over: number;
  prediction_window_open: boolean;
  last_six_balls: BallEvent[];
}

export type PredictionBucket = "0-5" | "6-10" | "11+";

export interface PredictionRecord {
  id: string;
  user_id: string;
  match_id: string;
  innings: number;
  over: number;
  bucket: PredictionBucket;
  points: number | null;
  actual_runs: number | null;
  created_at: string;
}

export interface LeaderboardEntry {
  rank: number;
  user_id: string;
  name: string;
  points: number;
  correct_predictions: number;
  total_predictions: number;
}

export interface ChatMessage {
  id: string;
  user_id: string;
  user_name: string;
  match_id: string;
  text: string;
  moderation_status: string;
  created_at: string;
}

export interface AdminStatus {
  simulator: {
    enabled: boolean;
    running: boolean;
    has_leader_lock: boolean;
    match_id: string;
    interval_seconds: number;
    balls_generated: number;
    last_ball_at: number | null;
    last_error: string | null;
  };
  commentary: {
    running: boolean;
    queue_size: number;
    processed_count: number;
    failed_count: number;
    pending_in_db: number;
    last_error: string | null;
    provider: string;
  };
  infrastructure: {
    database: string;
    redis_connected: boolean;
    active_ws_connections: number;
    ai_provider: string;
  };
  match: {
    id: string;
    title: string;
    status: string;
    current_innings: number;
    current_over: number;
    next_seq: number;
  };
  metrics: {
    total_users: number;
    total_balls: number;
    total_predictions: number;
    total_chat_messages: number;
  };
  recent_balls: BallEvent[];
}

export type WsIncomingEvent =
  | BallEvent
  | {
      type: "commentary";
      seq: number;
      ai_commentary: string;
      commentary_status: string;
    }
  | {
      type: "chat";
      message: ChatMessage;
    }
  | {
      type: "leaderboard_update";
      innings: number;
      over: number;
      scored_predictions: number;
    }
  | { type: "pong" };
