import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatTime(iso?: string | null): string {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
}

export function formatBallLabel(ball: {
  is_wicket: boolean;
  extra_type?: string | null;
  total_runs: number;
  runs_batter: number;
}): string {
  if (ball.is_wicket) return "W";
  if (ball.extra_type === "wide") return ball.total_runs > 1 ? `${ball.total_runs}WD` : "WD";
  if (ball.extra_type === "noball") return ball.runs_batter > 0 ? `${ball.total_runs}NB` : "NB";
  return String(ball.runs_batter);
}

/** Derive a clean 3-letter broadcast abbreviation from a full team name. */
export function getTeamCode(name: string): string {
  const cleaned = name.trim();
  if (!cleaned) return "TBC";
  const words = cleaned.split(/\s+/);
  if (words.length === 1) return words[0].slice(0, 3).toUpperCase();
  if (words[0].length <= 3) return words[0].toUpperCase();
  return words[0].slice(0, 3).toUpperCase();
}

/** Build 1-2 character avatar initials from a user display name. */
export function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "F";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}
