"use client";

import React, { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Radio, Sparkles } from "lucide-react";
import { Badge, Card } from "@/components/ui/primitives";
import type { BallEvent } from "@/types/cricket";
import { cn, formatBallLabel } from "@/lib/utils";

type FeedFilter = "all" | "boundaries" | "wickets" | "extras";

interface CommentaryFeedProps {
  balls: BallEvent[];
}

function getRowStyle(ball: BallEvent): {
  pill: string;
  rowBg: string;
  tag?: { label: string; variant: "solid-emerald" | "emerald" | "wicket" | "extra" };
} {
  if (ball.is_wicket) {
    return {
      pill: "bg-kb-wicket text-white border-kb-wicket shadow-sm",
      rowBg: "bg-[#FDF5F5]/80",
      tag: { label: "WICKET", variant: "wicket" },
    };
  }
  if (ball.runs_batter === 6) {
    return {
      pill: "bg-kb-emerald text-white border-kb-gold ring-2 ring-kb-champagne shadow-sm",
      rowBg: "bg-kb-mint/65",
      tag: { label: "SIX", variant: "solid-emerald" },
    };
  }
  if (ball.runs_batter === 4) {
    return {
      pill: "bg-kb-mint text-kb-emerald border-kb-emerald/35",
      rowBg: "bg-kb-mint/35",
      tag: { label: "FOUR", variant: "emerald" },
    };
  }
  if (ball.extra_type === "wide") {
    return {
      pill: "bg-kb-champagne text-[#8F6518] border-[#E3C174]",
      rowBg: "bg-[#FFFCF4]",
      tag: { label: "WIDE", variant: "extra" },
    };
  }
  if (ball.extra_type === "noball") {
    return {
      pill: "bg-kb-champagne text-[#8F6518] border-[#E3C174]",
      rowBg: "bg-[#FFFCF4]",
      tag: { label: "NO BALL", variant: "extra" },
    };
  }
  if (ball.runs_batter === 0) {
    return {
      pill: "bg-[#F0F3F1] text-[#6B7A72] border-[#DCE4DE]",
      rowBg: "bg-white",
    };
  }
  return {
    pill: "bg-white text-kb-emerald border-kb-emerald/30",
    rowBg: "bg-white",
  };
}

export function CommentaryFeed({ balls }: CommentaryFeedProps) {
  const [filter, setFilter] = useState<FeedFilter>("all");

  const counts = useMemo(() => {
    let boundaries = 0;
    let wickets = 0;
    let extras = 0;
    for (const b of balls) {
      if (b.runs_batter === 4 || b.runs_batter === 6) boundaries += 1;
      if (b.is_wicket) wickets += 1;
      if (b.extra_type) extras += 1;
    }
    return { all: balls.length, boundaries, wickets, extras };
  }, [balls]);

  const ordered = useMemo(() => {
    const filtered = balls.filter((b) => {
      if (filter === "boundaries") return b.runs_batter === 4 || b.runs_batter === 6;
      if (filter === "wickets") return b.is_wicket;
      if (filter === "extras") return Boolean(b.extra_type);
      return true;
    });
    return [...filtered].sort((a, b) => b.seq - a.seq);
  }, [balls, filter]);

  const filters: { id: FeedFilter; label: string; count: number }[] = [
    { id: "all", label: "All Balls", count: counts.all },
    { id: "boundaries", label: "4s & 6s", count: counts.boundaries },
    { id: "wickets", label: "Wickets", count: counts.wickets },
    { id: "extras", label: "Extras", count: counts.extras },
  ];

  return (
    <Card className="flex flex-col overflow-hidden">
      <div className="border-b border-kb-border px-5 py-4 space-y-3 bg-white">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-kb-mint text-kb-emerald">
              <Radio className="h-4 w-4" />
            </div>
            <div>
              <h2 className="font-display text-base font-bold text-kb-text leading-tight">
                Live Commentary
              </h2>
              <p className="text-[11px] text-kb-muted">
                Real-time ball-by-ball timeline &amp; AI insights
              </p>
            </div>
          </div>
          <Badge variant="neutral" className="font-mono">
            {balls.length} deliveries
          </Badge>
        </div>

        {/* Clean editorial filter pills */}
        <div
          className="flex items-center gap-1.5 overflow-x-auto pb-0.5"
          role="tablist"
          aria-label="Filter commentary"
        >
          {filters.map((f) => {
            const active = filter === f.id;
            return (
              <button
                key={f.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setFilter(f.id)}
                className={cn(
                  "shrink-0 rounded-full border px-3 py-1 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-kb-emerald/40",
                  active
                    ? "bg-kb-emerald text-white border-kb-emerald shadow-sm"
                    : "bg-kb-bg text-kb-muted border-kb-border hover:border-kb-emerald/35 hover:text-kb-emerald"
                )}
              >
                {f.label}{" "}
                <span className={cn("font-mono text-[10px] ml-0.5", active ? "text-white/80" : "opacity-75")}>
                  {f.count}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Timeline feed */}
      <div className="feed-scroll max-h-[580px] overflow-y-auto divide-y divide-kb-border/80">
        {ordered.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16 px-6 text-center bg-kb-bg/40">
            <div className="h-12 w-12 rounded-2xl bg-kb-mint border border-kb-emerald/20 flex items-center justify-center mb-3">
              <Radio className="h-5 w-5 text-kb-emerald animate-pulse" />
            </div>
            <p className="font-display text-sm font-bold text-kb-text">
              {balls.length === 0
                ? "Match starts shortly — predictions are open"
                : `No ${filter} deliveries recorded yet`}
            </p>
            <p className="text-xs text-kb-muted mt-1 max-w-xs">
              {balls.length === 0
                ? "Lock your Over 1 prediction now. Deliveries stream here live the instant they are bowled."
                : "Switch back to All Balls to view the complete live timeline."}
            </p>
          </div>
        ) : (
          <AnimatePresence initial={false}>
            {ordered.map((ball) => {
              const style = getRowStyle(ball);
              const overPrefix = Math.max(0, ball.over - 1);
              const overDisplay = ball.is_legal
                ? `${overPrefix}.${ball.ball_in_over}`
                : `${overPrefix}.${ball.ball_in_over}*`;

              return (
                <motion.article
                  key={ball.seq}
                  initial={{ opacity: 0, y: -8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.2 }}
                  className={cn(
                    "relative px-5 py-4 transition-colors hover:bg-kb-mint/25",
                    style.rowBg
                  )}
                >
                  <div className="flex items-start gap-4">
                    {/* Timeline Node */}
                    <div className="flex flex-col items-center shrink-0 pt-0.5 w-11">
                      <span
                        className={cn(
                          "inline-flex h-9 min-w-[2.4rem] items-center justify-center rounded-full border px-2 font-mono text-xs font-extrabold tabular-nums",
                          style.pill
                        )}
                      >
                        {formatBallLabel(ball)}
                      </span>
                      <span
                        className="font-mono text-[10px] font-medium text-kb-muted mt-1 tabular-nums"
                        title={ball.is_legal ? "Over.Ball" : "Extra delivery (re-bowled)"}
                      >
                        {overDisplay}
                      </span>
                    </div>

                    {/* Delivery Details & AI Commentary */}
                    <div className="min-w-0 flex-1 border-l border-kb-border pl-4">
                      <div className="flex flex-wrap items-center gap-2 mb-1">
                        <span className="text-xs font-semibold text-kb-text">
                          {ball.bowler}{" "}
                          <span className="text-kb-muted font-normal">to</span>{" "}
                          {ball.batter}
                        </span>
                        {style.tag && (
                          <Badge variant={style.tag.variant} className="text-[10px] py-0 px-2">
                            {style.tag.label}
                          </Badge>
                        )}
                        {ball.runs_extras > 0 && (
                          <span className="text-[10px] font-medium text-[#8F6518]">
                            +{ball.runs_extras} extra
                          </span>
                        )}
                        <span className="ml-auto font-mono text-[10px] text-kb-muted tabular-nums">
                          Inn {ball.innings} · #{ball.seq}
                        </span>
                      </div>

                      {ball.ai_commentary ? (
                        <p className="text-[13.5px] text-kb-text/90 leading-relaxed flex items-start gap-1.5">
                          <Sparkles className="h-3.5 w-3.5 text-kb-gold shrink-0 mt-1" />
                          <span>{ball.ai_commentary}</span>
                        </p>
                      ) : (
                        <p className="text-xs text-kb-muted italic flex items-center gap-1.5">
                          <span className="h-1.5 w-1.5 rounded-full bg-kb-gold animate-pulse" />
                          Generating AI commentary…
                        </p>
                      )}
                    </div>
                  </div>
                </motion.article>
              );
            })}
          </AnimatePresence>
        )}
      </div>
    </Card>
  );
}
