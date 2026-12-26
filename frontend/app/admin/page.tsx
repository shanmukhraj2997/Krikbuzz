"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  Database,
  Play,
  RefreshCw,
  Shield,
  Sparkles,
  Users,
  Zap,
} from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { Header } from "@/components/Header";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { ApiError, api } from "@/services/api";
import type { AdminStatus } from "@/types/cricket";
import { formatBallLabel } from "@/lib/utils";

const OUTCOMES = [
  { label: "Random Ball", value: "" },
  { label: "Dot (0)", value: "dot" },
  { label: "Single (1)", value: "single" },
  { label: "Four (4)", value: "four" },
  { label: "Six (6)", value: "six" },
  { label: "Wide", value: "wide" },
  { label: "No Ball", value: "noball" },
  { label: "Wicket (W)", value: "wicket" },
];

export default function AdminPage() {
  const { user, loading: authLoading } = useAuth();
  const [status, setStatus] = useState<AdminStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [simulating, setSimulating] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const fetchStatus = useCallback(async () => {
    try {
      const data = await api.getAdminStatus();
      setStatus(data);
      setError(null);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Could not load admin telemetry."
      );
    }
  }, []);

  useEffect(() => {
    if (user?.role === "admin") {
      fetchStatus();
      const id = setInterval(fetchStatus, 3000);
      return () => clearInterval(id);
    }
  }, [user, fetchStatus]);

  async function triggerBall(outcome?: string) {
    setSimulating(true);
    setActionMsg(null);
    try {
      const b = await api.simulateBall("demo", outcome || undefined);
      setActionMsg(
        `Delivered seq #${b.seq} (Over ${b.over}.${b.ball_in_over}): ${formatBallLabel(b)} by ${b.batter}`
      );
      await fetchStatus();
    } catch (err) {
      setActionMsg(
        err instanceof ApiError ? `Error: ${err.message}` : "Failed to trigger delivery."
      );
    } finally {
      setSimulating(false);
    }
  }

  return (
    <div className="min-h-screen bg-kb-bg pb-12">
      <Header />

      <main className="mx-auto max-w-6xl px-4 sm:px-6 pt-7 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="h-11 w-11 rounded-2xl bg-kb-champagne border border-kb-gold/50 flex items-center justify-center text-[#7D6021]">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <h1 className="font-display text-xl font-extrabold text-kb-text">
                Referee Control Panel
              </h1>
              <p className="text-xs text-kb-muted">
                Server-verified admin access · Live simulator &amp; AI queue diagnostics
              </p>
            </div>
          </div>

          {user?.role === "admin" && (
            <Button variant="outline" size="sm" onClick={fetchStatus}>
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </Button>
          )}
        </div>

        {authLoading ? (
          <div className="h-48 rounded-2xl bg-white animate-pulse border border-kb-border" />
        ) : !user || user.role !== "admin" ? (
          <Card className="p-9 text-center max-w-lg mx-auto">
            <div className="h-12 w-12 rounded-2xl bg-[#FDF1F0] text-kb-wicket flex items-center justify-center mx-auto mb-3">
              <Shield className="h-6 w-6" />
            </div>
            <h2 className="font-display text-lg font-bold text-kb-text mb-1">
              Admin Access Required
            </h2>
            <p className="text-xs text-kb-muted mb-5">
              This panel is enforced server-side. Fan tokens receive HTTP 403 on all simulation
              endpoints.
            </p>
            <div className="flex justify-center gap-2">
              <Link href="/login">
                <Button variant="primary" size="sm">
                  Sign in as Admin
                </Button>
              </Link>
              <Link href="/match/demo">
                <Button variant="secondary" size="sm">
                  Back to Live Match
                </Button>
              </Link>
            </div>
          </Card>
        ) : (
          <>
            {error && (
              <div className="rounded-xl border border-kb-wicket/30 bg-[#FDF1F0] px-4 py-3 text-xs font-medium text-kb-wicket">
                {error}
              </div>
            )}

            {status && (
              <>
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                  <Card className="p-5">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs font-medium text-kb-muted">Simulator</span>
                      <Activity className="h-4 w-4 text-kb-emerald" />
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-display text-xl font-extrabold text-kb-text">
                        {status.simulator.running ? "Running" : "Idle"}
                      </span>
                      <Badge variant={status.simulator.running ? "live" : "gold"}>
                        {status.simulator.interval_seconds}s
                      </Badge>
                    </div>
                    <p className="text-[11px] text-kb-muted mt-1.5">
                      Lock: {status.simulator.has_leader_lock ? "Leader" : "Standby"} · Seq #{status.match.next_seq}
                    </p>
                  </Card>

                  <Card className="p-5">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs font-medium text-kb-muted">Infrastructure</span>
                      <Database className="h-4 w-4 text-kb-emerald" />
                    </div>
                    <div className="font-display text-xl font-extrabold text-kb-text capitalize">
                      {status.infrastructure.database}
                    </div>
                    <p className="text-[11px] text-kb-muted mt-1.5">
                      Redis: {status.infrastructure.redis_connected ? "Connected" : "Fallback"} · WS: {status.infrastructure.active_ws_connections}
                    </p>
                  </Card>

                  <Card className="p-5">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs font-medium text-kb-muted">AI Commentary</span>
                      <Sparkles className="h-4 w-4 text-kb-gold" />
                    </div>
                    <div className="font-display text-xl font-extrabold text-kb-text capitalize">
                      {status.commentary.provider}
                    </div>
                    <p className="text-[11px] text-kb-muted mt-1.5">
                      Done: {status.commentary.processed_count} · Pending: {status.commentary.pending_in_db} · Err: {status.commentary.failed_count}
                    </p>
                  </Card>

                  <Card className="p-5">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs font-medium text-kb-muted">Engagement</span>
                      <Users className="h-4 w-4 text-kb-emerald" />
                    </div>
                    <div className="font-display text-xl font-extrabold text-kb-text tabular-nums">
                      {status.metrics.total_balls}{" "}
                      <span className="text-xs text-kb-muted font-medium">balls</span>
                    </div>
                    <p className="text-[11px] text-kb-muted mt-1.5">
                      {status.metrics.total_users} users · {status.metrics.total_predictions} picks · {status.metrics.total_chat_messages} msgs
                    </p>
                  </Card>
                </div>

                <Card className="p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                    <div className="flex items-center gap-2">
                      <Zap className="h-4 w-4 text-kb-emerald" />
                      <h2 className="font-display text-sm font-bold text-kb-text">
                        Manual Delivery Trigger (POST /api/matches/demo/simulate)
                      </h2>
                    </div>
                    <Link
                      href="/match/demo"
                      className="text-xs font-semibold text-kb-emerald hover:underline"
                    >
                      Open Live Match →
                    </Link>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {OUTCOMES.map((o) => (
                      <Button
                        key={o.label}
                        variant={o.value === "" ? "primary" : "outline"}
                        size="sm"
                        disabled={simulating}
                        onClick={() => triggerBall(o.value)}
                      >
                        <Play className="h-3 w-3" />
                        {o.label}
                      </Button>
                    ))}
                  </div>

                  {actionMsg && (
                    <p className="mt-3 rounded-xl border border-kb-success/25 bg-kb-mint px-3.5 py-2 text-xs font-mono font-semibold text-kb-forest">
                      {actionMsg}
                    </p>
                  )}
                </Card>

                <Card className="overflow-hidden">
                  <div className="border-b border-kb-border px-5 py-4 bg-white">
                    <h2 className="font-display text-sm font-bold text-kb-text">
                      Recent Deliveries
                    </h2>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-kb-bg text-kb-muted uppercase tracking-wider text-[10px] font-bold">
                        <tr>
                          <th className="px-5 py-3">Seq</th>
                          <th className="px-5 py-3">Inn·Ov</th>
                          <th className="px-5 py-3">Batter</th>
                          <th className="px-5 py-3">Bowler</th>
                          <th className="px-5 py-3">Result</th>
                          <th className="px-5 py-3">AI Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-kb-border">
                        {status.recent_balls.length === 0 ? (
                          <tr>
                            <td colSpan={6} className="px-5 py-10 text-center text-kb-muted">
                              No deliveries recorded yet.
                            </td>
                          </tr>
                        ) : (
                          status.recent_balls.map((b) => (
                            <tr key={b.seq} className="hover:bg-kb-mint/25 transition-colors">
                              <td className="px-5 py-3 font-mono text-kb-muted">#{b.seq}</td>
                              <td className="px-5 py-3 font-mono text-kb-muted">
                                {b.innings} · {b.over}.{b.ball_in_over}
                              </td>
                              <td className="px-5 py-3 font-semibold text-kb-text">{b.batter}</td>
                              <td className="px-5 py-3 text-kb-muted">{b.bowler}</td>
                              <td className="px-5 py-3 font-mono font-extrabold text-kb-emerald">
                                {formatBallLabel(b)}
                              </td>
                              <td className="px-5 py-3">
                                <Badge variant={b.commentary_status === "done" ? "emerald" : "gold"}>
                                  {b.commentary_status}
                                </Badge>
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                </Card>
              </>
            )}
          </>
        )}
      </main>
    </div>
  );
}
