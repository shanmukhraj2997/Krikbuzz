"use client";

import React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Activity, Target, User as UserIcon } from "lucide-react";
import { CricketBall3D } from "@/components/CricketBall3D";
import type { BallEvent, ScoreboardSummary } from "@/types/cricket";
import { cn, formatBallLabel, getTeamCode } from "@/lib/utils";

interface HeroScoreboardProps {
  scoreboard: ScoreboardSummary;
  latestBall: BallEvent | null;
}

function heroBallChipClass(ball: BallEvent): string {
  if (ball.is_wicket)
    return "bg-kb-wicket text-white border-[#f07d79] shadow-sm shadow-black/20";
  if (ball.extra_type)
    return "bg-kb-champagne text-[#6B531B] border-kb-gold";
  if (ball.runs_batter === 6)
    return "bg-white text-kb-forest border-kb-gold ring-1 ring-kb-gold/70 shadow-sm";
  if (ball.runs_batter === 4)
    return "bg-kb-mint text-kb-forest border-white/80";
  if (ball.runs_batter === 0)
    return "bg-white/10 text-white/75 border-white/20";
  return "bg-white/15 text-white border-white/30";
}

export function HeroScoreboard({ scoreboard, latestBall }: HeroScoreboardProps) {
  const teamACode = getTeamCode(scoreboard.team_a);
  const teamBCode = getTeamCode(scoreboard.team_b);
  const isTeamABatting = scoreboard.batting_team === scoreboard.team_a;

  const highlightEvent =
    latestBall?.is_wicket
      ? {
          label: "WICKET",
          badge: "bg-kb-wicket text-white border-[#f38e8a]",
          sweep: "from-kb-wicket/30 via-transparent to-transparent",
        }
      : latestBall?.runs_batter === 6
      ? {
          label: "SIX!",
          badge: "bg-kb-gold text-[#2B1F06] border-[#E7CD90]",
          sweep: "from-kb-gold/30 via-transparent to-transparent",
        }
      : latestBall?.runs_batter === 4
      ? {
          label: "FOUR!",
          badge: "bg-white text-kb-forest border-kb-mint",
          sweep: "from-white/20 via-transparent to-transparent",
        }
      : latestBall?.extra_type === "wide"
      ? {
          label: "WIDE BALL",
          badge: "bg-kb-champagne text-[#6B531B] border-kb-gold/70",
          sweep: "from-kb-gold/15 via-transparent to-transparent",
        }
      : latestBall?.extra_type === "noball"
      ? {
          label: "NO BALL",
          badge: "bg-kb-champagne text-[#6B531B] border-kb-gold/70",
          sweep: "from-kb-gold/15 via-transparent to-transparent",
        }
      : null;

  const ballsInCurrentOver = scoreboard.legal_balls % 6;
  const runsNeeded =
    scoreboard.target !== null ? Math.max(0, scoreboard.target - scoreboard.runs) : null;
  const prevInningsScore = scoreboard.target !== null ? scoreboard.target - 1 : null;

  return (
    <section
      aria-label="Live match scoreboard"
      className="relative overflow-hidden rounded-3xl hero-emerald shadow-hero border border-kb-forest/40 text-white"
    >
      {/* Subtle champagne top accent line */}
      <div className="h-[2px] w-full gold-hairline" />

      {/* Subtle boundary/wicket broadcast light sweep */}
      <AnimatePresence mode="wait">
        {highlightEvent && latestBall && (
          <motion.div
            key={`sweep-${latestBall.seq}`}
            initial={{ opacity: 0.85 }}
            animate={{ opacity: 0 }}
            transition={{ duration: 1.5, ease: "easeOut" }}
            className={cn(
              "pointer-events-none absolute inset-0 bg-gradient-to-br",
              highlightEvent.sweep
            )}
            aria-hidden="true"
          />
        )}
      </AnimatePresence>

      {/* Soft geometric pitch arcs behind hero */}
      <div
        className="pointer-events-none absolute -right-24 -top-24 h-80 w-80 rounded-full border border-white/10"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute -right-10 -top-10 h-56 w-56 rounded-full border border-kb-gold/20"
        aria-hidden="true"
      />

      {/* Subtle 3D cricket ball visual on wide screens */}
      <div className="hidden lg:block absolute right-8 top-1/2 -translate-y-1/2">
        <CricketBall3D className="h-36 w-36" />
      </div>

      <div className="relative z-10 p-5 sm:p-8 lg:pr-48 space-y-6">
        {/* Top Broadcast Eyebrow Row */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/12 border border-white/20 px-3 py-1 text-[11px] font-bold tracking-[0.12em] uppercase">
              <span className="h-2 w-2 rounded-full bg-[#A3F7C5] animate-live-pulse" />
              Live Match
            </span>
            <span className="text-[11px] font-semibold tracking-[0.14em] uppercase text-kb-champagne">
              Innings {scoreboard.current_innings}
            </span>
            <span className="hidden sm:inline text-white/30">•</span>
            <span className="hidden sm:inline text-xs font-medium text-white/80">
              {scoreboard.title}
            </span>
          </div>

          <AnimatePresence mode="wait">
            {highlightEvent && latestBall && (
              <motion.span
                key={`evt-${latestBall.seq}`}
                initial={{ opacity: 0, y: -6, scale: 0.92 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 6 }}
                transition={{ duration: 0.22 }}
                className={cn(
                  "inline-flex items-center rounded-full border px-3.5 py-1 text-xs font-extrabold tracking-[0.1em] uppercase",
                  highlightEvent.badge
                )}
              >
                {highlightEvent.label}
              </motion.span>
            )}
          </AnimatePresence>
        </div>

        {/* Main Scoreboard Grid */}
        <div className="grid grid-cols-1 md:grid-cols-12 gap-5 md:items-center">
          {/* Active Batting Team Hero Score */}
          <div className="md:col-span-7 flex flex-col gap-1">
            <div className="flex items-center gap-2.5">
              <span className="inline-flex h-8 min-w-[3.2rem] items-center justify-center rounded-lg bg-kb-champagne/18 border border-kb-gold/45 px-2.5 font-display text-xs font-extrabold tracking-[0.1em] text-kb-champagne">
                {isTeamABatting ? teamACode : teamBCode}
              </span>
              <span className="font-display text-sm sm:text-base font-semibold text-white/95 tracking-tight">
                {scoreboard.batting_team}
              </span>
              <span className="text-[10px] uppercase tracking-[0.12em] text-white/65 font-medium">
                Batting
              </span>
            </div>

            <div className="flex items-baseline gap-3.5 mt-1">
              <motion.span
                key={`${scoreboard.runs}-${scoreboard.wickets}`}
                initial={{ y: -5, opacity: 0.78 }}
                animate={{ y: 0, opacity: 1 }}
                transition={{ duration: 0.22 }}
                className="font-display text-5xl sm:text-7xl font-extrabold tracking-tight text-white tabular-nums leading-none"
                aria-live="polite"
              >
                {scoreboard.runs}
                <span className="text-kb-gold font-bold mx-1">/</span>
                {scoreboard.wickets}
              </motion.span>

              <div className="flex flex-col leading-tight">
                <span className="font-mono text-xl sm:text-2xl font-bold text-white/95 tabular-nums">
                  {scoreboard.overs}
                </span>
                <span className="text-[10px] uppercase tracking-[0.14em] text-white/65 font-semibold">
                  Overs
                </span>
              </div>
            </div>
          </div>

          {/* Opposition & Key Rate Metrics */}
          <div className="md:col-span-5 flex flex-col gap-3 md:items-end">
            <div className="flex flex-wrap items-center gap-2.5 md:justify-end">
              <span className="inline-flex h-7 items-center rounded-lg bg-white/10 border border-white/15 px-2 font-display text-[11px] font-bold tracking-[0.08em] text-white/85">
                {isTeamABatting ? teamBCode : teamACode}
              </span>
              <span className="text-xs sm:text-sm font-medium text-white/85">
                {scoreboard.bowling_team}
              </span>
              {prevInningsScore !== null && (
                <span className="font-mono text-xs font-bold text-kb-champagne bg-black/15 rounded-full px-2.5 py-0.5 tabular-nums">
                  Prev: {prevInningsScore}
                </span>
              )}
            </div>

            <div className="flex flex-wrap items-stretch gap-2.5">
              <div className="rounded-xl bg-white/10 border border-white/18 px-3.5 py-2 backdrop-blur-sm min-w-[110px]">
                <div className="flex items-center gap-1 text-[10px] uppercase tracking-[0.12em] text-white/70 font-semibold">
                  <Activity className="h-3 w-3 text-kb-gold" />
                  Run Rate
                </div>
                <div className="font-mono text-xl font-bold text-white tabular-nums mt-0.5">
                  {scoreboard.run_rate.toFixed(2)}
                </div>
              </div>

              {scoreboard.target !== null && (
                <div className="rounded-xl bg-kb-champagne/20 border border-kb-gold/50 px-3.5 py-2 min-w-[115px]">
                  <div className="flex items-center gap-1 text-[10px] uppercase tracking-[0.12em] text-kb-champagne font-semibold">
                    <Target className="h-3 w-3" />
                    Target {scoreboard.target}
                  </div>
                  <div className="font-mono text-sm font-bold text-white tabular-nums mt-1">
                    {runsNeeded === 0 ? "Scores level" : `Need ${runsNeeded} runs`}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Bottom Crease & Last 6 Balls Strip */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-t border-white/15 pt-4">
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-xs sm:text-sm">
            <div className="flex items-center gap-2 text-white/90">
              <UserIcon className="h-3.5 w-3.5 text-kb-gold shrink-0" />
              <span className="text-white/60 text-xs uppercase tracking-wider font-medium">
                Batters
              </span>
              <span className="font-semibold text-white">
                {scoreboard.current_batter || "Waiting for start"}
              </span>
              {scoreboard.non_striker && (
                <span className="text-white/75">&amp; {scoreboard.non_striker}</span>
              )}
            </div>
            <div className="flex items-center gap-2 text-white/90">
              <span className="text-white/60 text-xs uppercase tracking-wider font-medium">
                Bowler
              </span>
              <span className="font-semibold text-white">
                {scoreboard.current_bowler || "—"}
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-1 mr-1" aria-label={`${ballsInCurrentOver} of 6 legal balls bowled`}>
              <span className="text-[10px] uppercase tracking-[0.12em] text-white/65 font-semibold mr-1">
                Over
              </span>
              {[0, 1, 2, 3, 4, 5].map((i) => (
                <span
                  key={i}
                  className={cn(
                    "h-1.5 w-2.5 rounded-full transition-colors",
                    i < ballsInCurrentOver ? "bg-kb-gold" : "bg-white/20"
                  )}
                />
              ))}
            </div>

            <span className="text-[10px] uppercase tracking-[0.12em] text-white/65 font-semibold">
              Last 6
            </span>
            <div className="flex items-center gap-1.5">
              {scoreboard.last_six_balls.length === 0 ? (
                <span className="text-xs text-white/65 italic">Awaiting start…</span>
              ) : (
                scoreboard.last_six_balls.map((b) => (
                  <motion.span
                    key={b.seq}
                    initial={{ scale: 0.72, opacity: 0 }}
                    animate={{ scale: 1, opacity: 1 }}
                    transition={{ duration: 0.18 }}
                    title={`Over ${b.over}.${b.ball_in_over} — ${b.batter} off ${b.bowler}`}
                    className={cn(
                      "inline-flex h-8 min-w-[2rem] items-center justify-center rounded-full border px-2 font-mono text-xs font-extrabold tabular-nums",
                      heroBallChipClass(b)
                    )}
                  >
                    {formatBallLabel(b)}
                  </motion.span>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
