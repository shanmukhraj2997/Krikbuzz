"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, Lock, Sparkles, Target } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { ApiError, api } from "@/services/api";
import type {
  PredictionBucket,
  PredictionRecord,
  ScoreboardSummary,
} from "@/types/cricket";
import { cn } from "@/lib/utils";

const BUCKETS: { value: PredictionBucket; label: string; sub: string }[] = [
  { value: "0-5", label: "0–5", sub: "runs" },
  { value: "6-10", label: "6–10", sub: "runs" },
  { value: "11+", label: "11+", sub: "runs" },
];

interface PredictionsPanelProps {
  matchId: string;
  scoreboard: ScoreboardSummary;
  predictions: PredictionRecord[];
  onPredictionCreated: (pred: PredictionRecord) => void;
}

export function PredictionsPanel({
  matchId,
  scoreboard,
  predictions,
  onPredictionCreated,
}: PredictionsPanelProps) {
  const { user } = useAuth();
  const [selected, setSelected] = useState<PredictionBucket>("6-10");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const targetInnings = scoreboard.prediction_innings;
  const targetOver = scoreboard.prediction_over;

  useEffect(() => {
    setFeedback(null);
  }, [targetInnings, targetOver]);

  const existingForTarget = predictions.find(
    (p) => p.innings === targetInnings && p.over === targetOver
  );

  const legalBallsThisOver = scoreboard.legal_balls % 6;
  const ballsLeftUntilNext =
    scoreboard.legal_balls === 0 && scoreboard.current_over === 1
      ? null
      : 6 - legalBallsThisOver;

  async function handleSubmit() {
    setFeedback(null);
    if (!user) {
      setFeedback({ type: "err", text: "Please sign in to submit predictions." });
      return;
    }
    setSubmitting(true);
    try {
      const created = await api.submitPrediction(matchId, {
        innings: targetInnings,
        over: targetOver,
        bucket: selected,
      });
      onPredictionCreated(created);
      setFeedback({
        type: "ok",
        text: `Locked ${created.bucket} runs for Over ${targetOver}. Exact +10 · Adjacent +3.`,
      });
    } catch (err) {
      if (err instanceof ApiError) {
        setFeedback({ type: "err", text: err.message });
      } else {
        setFeedback({ type: "err", text: "Could not submit prediction. Please retry." });
      }
    } finally {
      setSubmitting(false);
    }
  }

  const recentHistory = predictions.slice(0, 4);
  const latestScored = recentHistory.find((p) => p.points !== null && p.points > 0);

  return (
    <Card id="predictions" className="p-5 scroll-mt-24">
      <div className="flex items-start justify-between gap-2 mb-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-kb-mint text-kb-emerald">
            <Target className="h-4 w-4" />
          </div>
          <div>
            <h3 className="font-display text-base font-bold text-kb-emerald leading-tight">
              Next-Over Prediction
            </h3>
            <p className="text-[11px] text-kb-muted">
              Total runs incl. extras · Exact +10, Adjacent +3
            </p>
          </div>
        </div>
        <Badge variant="gold" className="font-mono shrink-0">
          Inn {targetInnings} · O{targetOver}
        </Badge>
      </div>

      {/* Live lock window progress */}
      <div className="mt-3 mb-3.5">
        <div className="flex items-center justify-between text-[11px] mb-1.5">
          <span className="text-kb-muted font-medium">Prediction Window</span>
          {ballsLeftUntilNext !== null ? (
            <span className="font-mono font-semibold text-kb-forest">
              Locks in {ballsLeftUntilNext} ball{ballsLeftUntilNext === 1 ? "" : "s"}
            </span>
          ) : (
            <span className="font-semibold text-kb-success">Open before first ball</span>
          )}
        </div>
        <div className="h-1.5 w-full rounded-full bg-kb-bg overflow-hidden border border-kb-border">
          <div
            className="h-full rounded-full bg-gradient-to-r from-kb-emerald to-kb-gold transition-all duration-300"
            style={{
              width:
                ballsLeftUntilNext !== null
                  ? `${Math.min(100, (legalBallsThisOver / 6) * 100)}%`
                  : "12%",
            }}
          />
        </div>
      </div>

      {existingForTarget ? (
        <motion.div
          initial={{ opacity: 0, scale: 0.98 }}
          animate={{ opacity: 1, scale: 1 }}
          className="rounded-2xl border border-kb-border bg-kb-bg p-4 flex items-center justify-between gap-3"
        >
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white border border-kb-border text-kb-muted">
              <Lock className="h-4 w-4" />
            </div>
            <div>
              <p className="text-xs font-bold text-kb-text">
                Prediction locked for Over {targetOver}
              </p>
              <p className="text-[11px] text-kb-muted mt-0.5">
                Your pick:{" "}
                <span className="font-mono font-bold text-kb-emerald">
                  {existingForTarget.bucket} runs
                </span>{" "}
                · scored when the over ends
              </p>
            </div>
          </div>
          <Badge variant="neutral">Locked</Badge>
        </motion.div>
      ) : (
        <div className="space-y-3">
          <div
            className="grid grid-cols-3 gap-2.5"
            role="radiogroup"
            aria-label="Run prediction bucket"
          >
            {BUCKETS.map((b) => {
              const active = selected === b.value;
              return (
                <motion.button
                  key={b.value}
                  type="button"
                  whileTap={{ scale: 0.97 }}
                  role="radio"
                  aria-checked={active}
                  onClick={() => setSelected(b.value)}
                  className={cn(
                    "rounded-2xl border px-3 py-3.5 text-center transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-kb-emerald/40",
                    active
                      ? "bg-kb-emerald text-white border-kb-gold ring-2 ring-kb-champagne shadow-md shadow-kb-emerald/20"
                      : "bg-white text-kb-emerald border-kb-border hover:border-kb-emerald/50 hover:bg-kb-mint/35"
                  )}
                >
                  <div className="font-display text-xl font-extrabold tabular-nums leading-none">
                    {b.label}
                  </div>
                  <div
                    className={cn(
                      "text-[11px] font-medium mt-1",
                      active ? "text-white/85" : "text-kb-muted"
                    )}
                  >
                    {b.sub}
                  </div>
                </motion.button>
              );
            })}
          </div>

          {user ? (
            <Button
              type="button"
              variant="primary"
              size="lg"
              className="w-full rounded-xl"
              disabled={submitting}
              onClick={handleSubmit}
            >
              <Sparkles className="h-4 w-4 text-kb-champagne" />
              {submitting
                ? "Locking prediction…"
                : `Submit ${selected} runs for Over ${targetOver}`}
            </Button>
          ) : (
            <Link href="/login" className="block">
              <Button variant="secondary" size="lg" className="w-full rounded-xl">
                Sign in to predict Over {targetOver}
              </Button>
            </Link>
          )}
        </div>
      )}

      <AnimatePresence>
        {feedback && (
          <motion.div
            key={feedback.text}
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            role="status"
            className={cn(
              "mt-3 rounded-xl border px-3.5 py-2.5 text-xs font-medium",
              feedback.type === "ok"
                ? "border-kb-success/25 bg-kb-mint text-kb-forest"
                : "border-kb-wicket/30 bg-[#FDF1F0] text-kb-wicket"
            )}
          >
            {feedback.text}
          </motion.div>
        )}
      </AnimatePresence>

      {latestScored && !feedback && (
        <motion.div
          key={`win-${latestScored.id}`}
          initial={{ opacity: 0, scale: 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          className="mt-3 rounded-xl border border-kb-gold/55 bg-kb-champagne/70 px-3.5 py-2.5 text-xs text-[#5E4817] flex items-center justify-between font-medium"
        >
          <span>
            Over {latestScored.over} finished ({latestScored.actual_runs} runs)
          </span>
          <span className="font-mono font-extrabold text-kb-forest">
            +{latestScored.points} pts
          </span>
        </motion.div>
      )}

      {recentHistory.length > 0 && (
        <div className="mt-4 border-t border-kb-border pt-3.5">
          <p className="text-[10px] uppercase tracking-[0.14em] text-kb-muted font-bold mb-2">
            Your Recent Picks
          </p>
          <div className="space-y-1.5">
            {recentHistory.map((p) => (
              <div
                key={p.id}
                className="flex items-center justify-between rounded-xl bg-kb-bg px-3 py-2 text-xs"
              >
                <span className="font-mono text-kb-muted">
                  I{p.innings}·O{p.over}{" "}
                  <span className="font-bold text-kb-text ml-1">{p.bucket}</span>
                </span>
                {p.points === null ? (
                  <span className="text-[11px] font-medium text-kb-muted">Pending</span>
                ) : p.points === 10 ? (
                  <span className="inline-flex items-center gap-1 font-mono font-bold text-kb-success">
                    <CheckCircle2 className="h-3.5 w-3.5" />+{p.points} ({p.actual_runs}r)
                  </span>
                ) : p.points === 3 ? (
                  <span className="font-mono font-bold text-[#8F6518]">
                    +{p.points} ({p.actual_runs}r)
                  </span>
                ) : (
                  <span className="font-mono text-kb-muted">0 ({p.actual_runs}r)</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}
