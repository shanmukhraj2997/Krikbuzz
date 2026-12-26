"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  MessageSquare,
  Radio,
  RefreshCw,
  Sparkles,
  Target,
  Trophy,
  WifiOff,
  X,
} from "lucide-react";
import { AskMatchPanel } from "@/components/AskMatchPanel";
import { useAuth } from "@/components/AuthProvider";
import { CommentaryFeed } from "@/components/CommentaryFeed";
import { FanChatPanel } from "@/components/FanChatPanel";
import { Header } from "@/components/Header";
import { HeroScoreboard } from "@/components/HeroScoreboard";
import { LeaderboardPanel } from "@/components/LeaderboardPanel";
import { MomentumChart } from "@/components/MomentumChart";
import { PredictionsPanel } from "@/components/PredictionsPanel";
import { Button, Card } from "@/components/ui/primitives";
import { useMatchSocket } from "@/hooks/useMatchSocket";
import { api } from "@/services/api";
import type {
  BallEvent,
  ChatMessage,
  LeaderboardEntry,
  PredictionRecord,
  ScoreboardSummary,
} from "@/types/cricket";
import { cn } from "@/lib/utils";

type MobileTab = "live" | "predict" | "ranks" | "chat" | "ai";

export function MatchCentre({ matchId }: { matchId: string }) {
  const { user } = useAuth();
  const [scoreboard, setScoreboard] = useState<ScoreboardSummary | null>(null);
  const [balls, setBalls] = useState<BallEvent[]>([]);
  const [leaderboard, setLeaderboard] = useState<LeaderboardEntry[]>([]);
  const [predictions, setPredictions] = useState<PredictionRecord[]>([]);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [mobileTab, setMobileTab] = useState<MobileTab>("live");
  const [unreadChat, setUnreadChat] = useState(0);
  const [aiDrawerOpen, setAiDrawerOpen] = useState(false);

  const refreshScoreboard = useCallback(async () => {
    try {
      const sb = await api.getMatch(matchId);
      setScoreboard(sb);
    } catch {
      // ignore transient refresh failures
    }
  }, [matchId]);

  const refreshLeaderboard = useCallback(async () => {
    try {
      const res = await api.getLeaderboard(matchId);
      setLeaderboard(res.leaderboard);
    } catch {
      // ignore
    }
  }, [matchId]);

  const refreshMyPredictions = useCallback(async () => {
    if (!user) {
      setPredictions([]);
      return;
    }
    try {
      const res = await api.getMyPredictions(matchId);
      setPredictions(res.predictions);
    } catch {
      // ignore
    }
  }, [matchId, user]);

  const handleBall = useCallback(
    (incoming: BallEvent) => {
      setBalls((prev) => {
        if (prev.some((b) => b.seq === incoming.seq)) return prev;
        const merged = [...prev, incoming].sort((a, b) => a.seq - b.seq);
        return merged.slice(-200);
      });
      refreshScoreboard();
    },
    [refreshScoreboard]
  );

  const handleCommentary = useCallback((seq: number, text: string, status: string) => {
    setBalls((prev) =>
      prev.map((b) =>
        b.seq === seq ? { ...b, ai_commentary: text, commentary_status: status } : b
      )
    );
  }, []);

  const handleChat = useCallback(
    (msg: ChatMessage) => {
      setChatMessages((prev) => {
        if (prev.some((m) => m.id === msg.id)) return prev;
        return [...prev, msg];
      });
      setUnreadChat((u) => (mobileTab === "chat" ? 0 : u + 1));
    },
    [mobileTab]
  );

  const handleLeaderboardUpdate = useCallback(() => {
    refreshLeaderboard();
    refreshMyPredictions();
  }, [refreshLeaderboard, refreshMyPredictions]);

  const { status: wsStatus, syncLastSeq, reconnectNow } = useMatchSocket({
    matchId,
    initialSince: 0,
    onBall: handleBall,
    onCommentary: handleCommentary,
    onChat: handleChat,
    onLeaderboardUpdate: handleLeaderboardUpdate,
  });

  const loadInitialData = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [sb, ballRes, lbRes, chatRes] = await Promise.all([
        api.getMatch(matchId),
        api.getBalls(matchId, 0),
        api.getLeaderboard(matchId),
        api.getChat(matchId),
      ]);
      setScoreboard(sb);
      setBalls((prev) => {
        const bySeq = new Map<number, BallEvent>();
        for (const b of ballRes.balls) bySeq.set(b.seq, b);
        for (const b of prev) {
          const existing = bySeq.get(b.seq);
          if (!existing) bySeq.set(b.seq, b);
          else if (!existing.ai_commentary && b.ai_commentary) bySeq.set(b.seq, b);
        }
        const merged = Array.from(bySeq.values()).sort((a, b) => a.seq - b.seq);
        if (merged.length > 0) {
          syncLastSeq(merged[merged.length - 1].seq);
        }
        return merged.slice(-200);
      });
      setLeaderboard(lbRes.leaderboard);
      setChatMessages(chatRes.messages);
    } catch (err) {
      setLoadError(
        err instanceof Error ? err.message : "Could not load live match data."
      );
    } finally {
      setLoading(false);
    }
  }, [matchId, syncLastSeq]);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  useEffect(() => {
    refreshMyPredictions();
  }, [refreshMyPredictions]);

  useEffect(() => {
    if (mobileTab === "chat") setUnreadChat(0);
  }, [mobileTab]);

  const handleNavigateSection = useCallback((section: "predictions" | "leaderboard" | "ai") => {
    if (section === "ai") {
      setAiDrawerOpen(true);
      setMobileTab("ai");
      return;
    }
    const el = document.getElementById(section);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
  }, []);

  const latestBall = balls.length > 0 ? balls[balls.length - 1] : null;

  return (
    <div className="min-h-screen flex flex-col bg-kb-bg pb-20 lg:pb-12">
      <Header
        wsStatus={wsStatus}
        onReconnect={reconnectNow}
        onNavigateSection={handleNavigateSection}
      />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 sm:px-6 pt-6 space-y-6">
        {wsStatus === "reconnecting" && (
          <div className="flex items-center justify-between gap-3 rounded-2xl border border-kb-gold/50 bg-kb-champagne px-4 py-2.5 text-xs font-medium text-[#6B531B]">
            <div className="flex items-center gap-2">
              <WifiOff className="h-4 w-4 shrink-0" />
              <span>Connection interrupted — reconnecting with gap-free ball replay…</span>
            </div>
            <Button variant="gold" size="sm" onClick={reconnectNow}>
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </Button>
          </div>
        )}

        {loading && !scoreboard ? (
          <div className="space-y-6">
            <div className="h-56 rounded-3xl bg-kb-mint/70 animate-pulse border border-kb-border" />
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <div className="lg:col-span-7 h-96 rounded-2xl bg-white animate-pulse border border-kb-border" />
              <div className="lg:col-span-5 h-96 rounded-2xl bg-white animate-pulse border border-kb-border" />
            </div>
          </div>
        ) : loadError && !scoreboard ? (
          <Card className="p-10 text-center max-w-lg mx-auto my-8">
            <p className="font-display text-base font-bold text-kb-wicket mb-2">
              Unable to connect to Krikbuzz Live backend
            </p>
            <p className="text-xs text-kb-muted mb-5">{loadError}</p>
            <Button onClick={loadInitialData}>
              <RefreshCw className="h-4 w-4" />
              Retry Connection
            </Button>
          </Card>
        ) : scoreboard ? (
          <motion.div
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25 }}
            className="space-y-6"
          >
            <HeroScoreboard scoreboard={scoreboard} latestBall={latestBall} />

            {/* Desktop Two-Column Broadcast Layout */}
            <div className="hidden lg:grid lg:grid-cols-12 gap-6 items-start">
              <div className="lg:col-span-7 space-y-6">
                <CommentaryFeed balls={balls} />
                <MomentumChart balls={balls} currentInnings={scoreboard.current_innings} />
              </div>

              <div className="lg:col-span-5 space-y-6">
                <PredictionsPanel
                  matchId={matchId}
                  scoreboard={scoreboard}
                  predictions={predictions}
                  onPredictionCreated={(p) =>
                    setPredictions((prev) => [p, ...prev])
                  }
                />
                <LeaderboardPanel entries={leaderboard} loading={loading} />
                <FanChatPanel
                  matchId={matchId}
                  messages={chatMessages}
                  onMessagePosted={handleChat}
                  wsConnected={wsStatus === "connected"}
                />
              </div>
            </div>

            {/* Mobile Single-Column Tabbed Experience */}
            <div className="lg:hidden space-y-5">
              {mobileTab === "live" && (
                <>
                  <CommentaryFeed balls={balls} />
                  <MomentumChart balls={balls} currentInnings={scoreboard.current_innings} />
                </>
              )}
              {mobileTab === "predict" && (
                <PredictionsPanel
                  matchId={matchId}
                  scoreboard={scoreboard}
                  predictions={predictions}
                  onPredictionCreated={(p) =>
                    setPredictions((prev) => [p, ...prev])
                  }
                />
              )}
              {mobileTab === "ranks" && (
                <LeaderboardPanel entries={leaderboard} loading={loading} />
              )}
              {mobileTab === "chat" && (
                <FanChatPanel
                  matchId={matchId}
                  messages={chatMessages}
                  onMessagePosted={handleChat}
                  wsConnected={wsStatus === "connected"}
                />
              )}
              {mobileTab === "ai" && <AskMatchPanel matchId={matchId} />}
            </div>
          </motion.div>
        ) : null}
      </main>

      {/* Desktop Floating Krikbuzz AI Assistant */}
      <div className="hidden lg:block fixed bottom-6 right-6 z-50">
        <AnimatePresence>
          {aiDrawerOpen && (
            <motion.div
              initial={{ opacity: 0, y: 12, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 12, scale: 0.96 }}
              transition={{ duration: 0.2 }}
              className="mb-3 w-[390px] rounded-2xl shadow-2xl shadow-kb-forest/15"
            >
              <AskMatchPanel matchId={matchId} className="border-kb-gold/45" />
            </motion.div>
          )}
        </AnimatePresence>

        <div className="flex justify-end">
          <Button
            type="button"
            variant={aiDrawerOpen ? "outline" : "primary"}
            size="lg"
            onClick={() => setAiDrawerOpen((v) => !v)}
            aria-expanded={aiDrawerOpen}
            aria-label={aiDrawerOpen ? "Close Krikbuzz AI" : "Open Krikbuzz AI"}
            className="rounded-full shadow-float px-5 border border-kb-gold/40"
          >
            {aiDrawerOpen ? (
              <>
                <X className="h-4 w-4" />
                Close AI
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4 text-kb-champagne" />
                Krikbuzz AI
              </>
            )}
          </Button>
        </div>
      </div>

      {/* Sticky Mobile Bottom Navigation */}
      <nav
        aria-label="Match sections"
        className="lg:hidden fixed bottom-0 inset-x-0 z-40 border-t border-kb-border bg-white/95 backdrop-blur-md"
      >
        <div className="grid grid-cols-5 h-16">
          {(
            [
              { id: "live", label: "Live", icon: Radio },
              { id: "predict", label: "Predict", icon: Target },
              { id: "ranks", label: "Ranks", icon: Trophy },
              { id: "chat", label: "Chat", icon: MessageSquare },
              { id: "ai", label: "AI", icon: Sparkles },
            ] as const
          ).map((item) => {
            const active = mobileTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setMobileTab(item.id)}
                className={cn(
                  "relative flex flex-col items-center justify-center gap-1 text-[11px] font-semibold transition",
                  active ? "text-kb-emerald" : "text-kb-muted"
                )}
              >
                <span
                  className={cn(
                    "relative flex h-7 w-10 items-center justify-center rounded-full transition",
                    active && "bg-kb-mint"
                  )}
                >
                  <item.icon className="h-4 w-4" />
                  {item.id === "chat" && unreadChat > 0 && (
                    <span className="absolute top-0.5 right-1.5 h-2 w-2 rounded-full bg-kb-gold ring-2 ring-white" />
                  )}
                </span>
                {item.label}
              </button>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
