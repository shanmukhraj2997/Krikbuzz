"use client";

import React from "react";
import { Crown, Trophy } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { Badge, Card } from "@/components/ui/primitives";
import type { LeaderboardEntry } from "@/types/cricket";
import { cn, getInitials } from "@/lib/utils";

interface LeaderboardPanelProps {
  entries: LeaderboardEntry[];
  loading?: boolean;
}

function rankStyle(rank: number): {
  card: string;
  avatar: string;
  badge: string;
} {
  if (rank === 1) {
    return {
      card: "bg-kb-champagne/65 border-kb-gold/65 shadow-sm",
      avatar: "bg-gradient-to-br from-[#D8B972] to-[#A88235] text-white",
      badge: "bg-kb-gold text-white",
    };
  }
  if (rank === 2) {
    return {
      card: "bg-[#F4F6F5] border-[#CFD6D2]",
      avatar: "bg-gradient-to-br from-[#9CA7A2] to-[#6B7671] text-white",
      badge: "bg-[#8B9590] text-white",
    };
  }
  if (rank === 3) {
    return {
      card: "bg-[#FAF3EC] border-[#DFC0A3]",
      avatar: "bg-gradient-to-br from-[#C89364] to-[#98663B] text-white",
      badge: "bg-[#B37E4F] text-white",
    };
  }
  return {
    card: "bg-white border-kb-border",
    avatar: "bg-kb-mint text-kb-forest",
    badge: "bg-kb-bg text-kb-muted",
  };
}

export function LeaderboardPanel({ entries, loading = false }: LeaderboardPanelProps) {
  const { user } = useAuth();

  return (
    <Card id="leaderboard" className="p-5 scroll-mt-24">
      <div className="flex items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-kb-champagne text-[#8F6518]">
            <Trophy className="h-4 w-4" />
          </div>
          <div>
            <h3 className="font-display text-base font-bold text-kb-emerald leading-tight">
              Leaderboard
            </h3>
            <p className="text-[11px] text-kb-muted">Top predictors this match</p>
          </div>
        </div>
        <Badge variant="gold" className="font-mono">
          {entries.length} ranked
        </Badge>
      </div>

      {loading && entries.length === 0 ? (
        <div className="space-y-2">
          {[0, 1, 2].map((i) => (
            <div key={i} className="h-12 rounded-2xl bg-kb-bg animate-pulse" />
          ))}
        </div>
      ) : entries.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-kb-border bg-kb-bg/60 py-9 px-4 text-center">
          <Trophy className="h-6 w-6 text-kb-gold/80 mx-auto mb-2" />
          <p className="text-xs font-medium text-kb-text">No rankings yet</p>
          <p className="text-[11px] text-kb-muted mt-0.5">
            Predict the next over to claim the #1 champagne spot!
          </p>
        </div>
      ) : (
        <div className="space-y-2 max-h-72 overflow-y-auto feed-scroll pr-0.5">
          {entries.map((entry) => {
            const isMe = user?.id === entry.user_id;
            const style = rankStyle(entry.rank);
            return (
              <div
                key={entry.user_id}
                className={cn(
                  "flex items-center justify-between gap-3 rounded-2xl border px-3.5 py-2.5 transition",
                  style.card,
                  isMe && entry.rank > 3 && "border-kb-emerald/50 bg-kb-mint/45"
                )}
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <span
                    className={cn(
                      "flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-mono text-[11px] font-bold",
                      style.badge
                    )}
                  >
                    {entry.rank === 1 ? <Crown className="h-3.5 w-3.5" /> : entry.rank}
                  </span>

                  <div
                    className={cn(
                      "flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-[11px] font-bold",
                      style.avatar
                    )}
                  >
                    {getInitials(entry.name)}
                  </div>

                  <div className="min-w-0">
                    <p className="truncate text-xs font-bold text-kb-text">
                      {entry.name}{" "}
                      {isMe && <span className="text-kb-emerald font-semibold">(You)</span>}
                    </p>
                    <p className="text-[10px] text-kb-muted">
                      {entry.correct_predictions} exact · {entry.total_predictions} picks
                    </p>
                  </div>
                </div>

                <div className="text-right shrink-0">
                  <div className="font-mono text-sm font-extrabold text-kb-forest tabular-nums leading-none">
                    {entry.points}
                  </div>
                  <div className="text-[10px] text-kb-muted font-medium">pts</div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}
