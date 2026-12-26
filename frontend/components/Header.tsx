"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ChevronDown,
  LogOut,
  RefreshCw,
  Shield,
  Sparkles,
  Wifi,
  WifiOff,
} from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { Badge, Button } from "@/components/ui/primitives";
import type { ConnectionStatus } from "@/hooks/useMatchSocket";
import { api } from "@/services/api";
import type { ScoreboardSummary } from "@/types/cricket";
import { cn, getInitials } from "@/lib/utils";

interface HeaderProps {
  wsStatus?: ConnectionStatus;
  onReconnect?: () => void;
  onNavigateSection?: (section: "predictions" | "leaderboard" | "ai") => void;
}

/** Crisp geometric cricket ball brand mark */
function BrandMark() {
  return (
    <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-kb-forest to-kb-emerald text-white shadow-sm shadow-kb-emerald/25">
      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" aria-hidden="true">
        <circle cx="12" cy="12" r="8" stroke="#FFFFFF" strokeWidth="1.75" />
        <path
          d="M6.8 7.4C9.5 9.8 11.4 13.8 13.2 17.6"
          stroke="#C7A45B"
          strokeWidth="1.6"
          strokeDasharray="2.2 2"
          strokeLinecap="round"
        />
        <path
          d="M10.4 6.2C13.1 8.6 15 12.6 16.8 16.4"
          stroke="#F5EBD3"
          strokeWidth="1.2"
          strokeDasharray="2 2.2"
          strokeLinecap="round"
        />
      </svg>
    </div>
  );
}

export function Header({ wsStatus, onReconnect, onNavigateSection }: HeaderProps) {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const [matchesOpen, setMatchesOpen] = useState(false);
  const [matches, setMatches] = useState<ScoreboardSummary[]>([]);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!matchesOpen) return;
    api
      .getMatches()
      .then((res) => setMatches(res.matches))
      .catch(() => {});
  }, [matchesOpen]);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMatchesOpen(false);
      }
    }
    if (matchesOpen) {
      document.addEventListener("mousedown", handleOutside);
      return () => document.removeEventListener("mousedown", handleOutside);
    }
  }, [matchesOpen]);

  const isMatchPage = pathname?.startsWith("/match");

  const statusMeta =
    wsStatus === "connected"
      ? {
          label: "Connected",
          shortLabel: "Live",
          icon: Wifi,
          color: "text-kb-emerald border-kb-emerald/25 bg-kb-mint",
        }
      : wsStatus === "reconnecting"
      ? {
          label: "Syncing",
          shortLabel: "Sync",
          icon: RefreshCw,
          color: "text-[#8F6518] border-[#E7C983] bg-kb-champagne",
        }
      : wsStatus === "offline"
      ? {
          label: "Offline",
          shortLabel: "Off",
          icon: WifiOff,
          color: "text-kb-wicket border-kb-wicket/30 bg-[#FDF1F0]",
        }
      : null;

  return (
    <header className="sticky top-0 z-40 border-b border-kb-border bg-white/95 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-2 sm:gap-4 px-4 sm:px-6">
        {/* Left: Brand */}
        <div className="flex items-center gap-3 min-w-0">
          <Link
            href="/match/demo"
            className="flex items-center gap-2.5 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-kb-emerald/40"
          >
            <BrandMark />
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="font-display font-extrabold tracking-tight text-kb-text text-[17px] leading-none">
                  Krikbuzz <span className="text-kb-emerald">Live</span>
                </span>
                <Badge variant="live" className="hidden sm:inline-flex py-[1px] px-2 text-[10px]">
                  <span className="h-1.5 w-1.5 rounded-full bg-kb-emerald animate-live-pulse" />
                  LIVE
                </Badge>
              </div>
              <p className="hidden sm:block text-[10px] tracking-[0.14em] uppercase text-kb-muted mt-0.5 font-medium">
                Premium Cricket
              </p>
            </div>
          </Link>
        </div>

        {/* Center: Desktop Primary Navigation */}
        <nav className="hidden lg:flex items-center gap-1" aria-label="Primary navigation">
          <Link
            href="/match/demo"
            className={cn(
              "rounded-full px-3.5 py-1.5 text-sm font-medium transition",
              isMatchPage
                ? "bg-kb-mint text-kb-emerald font-semibold"
                : "text-kb-muted hover:text-kb-forest hover:bg-kb-bg"
            )}
          >
            Home
          </Link>

          <div className="relative" ref={menuRef}>
            <button
              type="button"
              onClick={() => setMatchesOpen((v) => !v)}
              aria-expanded={matchesOpen}
              className="inline-flex items-center gap-1 rounded-full px-3.5 py-1.5 text-sm font-medium text-kb-muted hover:text-kb-forest hover:bg-kb-bg transition"
            >
              Matches
              <ChevronDown
                className={cn("h-3.5 w-3.5 transition-transform", matchesOpen && "rotate-180")}
              />
            </button>

            {matchesOpen && (
              <div className="absolute left-0 mt-2 w-72 rounded-2xl border border-kb-border bg-white p-2 shadow-card-hover z-50">
                <p className="px-2.5 py-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-kb-muted">
                  Live Fixtures
                </p>
                {matches.length === 0 ? (
                  <p className="px-2.5 py-3 text-xs text-kb-muted">Loading matches…</p>
                ) : (
                  matches.map((m) => (
                    <Link
                      key={m.id}
                      href={`/match/${m.id}`}
                      onClick={() => setMatchesOpen(false)}
                      className="flex items-center justify-between gap-2 rounded-xl px-2.5 py-2 hover:bg-kb-mint/60 transition"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-xs font-semibold text-kb-text">
                          {m.team_a} vs {m.team_b}
                        </p>
                        <p className="text-[11px] font-mono text-kb-muted tabular-nums">
                          {m.runs}/{m.wickets} ({m.overs})
                        </p>
                      </div>
                      <Badge variant="live" className="text-[10px] shrink-0">
                        LIVE
                      </Badge>
                    </Link>
                  ))
                )}
              </div>
            )}
          </div>

          {onNavigateSection ? (
            <>
              <button
                type="button"
                onClick={() => onNavigateSection("predictions")}
                className="rounded-full px-3.5 py-1.5 text-sm font-medium text-kb-muted hover:text-kb-forest hover:bg-kb-bg transition"
              >
                Predictions
              </button>
              <button
                type="button"
                onClick={() => onNavigateSection("leaderboard")}
                className="rounded-full px-3.5 py-1.5 text-sm font-medium text-kb-muted hover:text-kb-forest hover:bg-kb-bg transition"
              >
                Leaderboard
              </button>
              <button
                type="button"
                onClick={() => onNavigateSection("ai")}
                className="inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-semibold text-kb-emerald hover:bg-kb-mint/70 transition"
              >
                <Sparkles className="h-3.5 w-3.5 text-kb-gold" />
                Ask AI
              </button>
            </>
          ) : (
            <Link
              href="/match/demo#predictions"
              className="rounded-full px-3.5 py-1.5 text-sm font-medium text-kb-muted hover:text-kb-forest hover:bg-kb-bg transition"
            >
              Predictions
            </Link>
          )}
        </nav>

        {/* Right: Connection + Admin + Profile/Auth */}
        <div className="flex items-center gap-1.5 sm:gap-2.5">
          {statusMeta && (
            <button
              type="button"
              onClick={onReconnect}
              title="Click to reconnect WebSocket feed"
              aria-label={`WebSocket status: ${statusMeta.label}. Click to reconnect.`}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition hover:brightness-95",
                statusMeta.color
              )}
            >
              <statusMeta.icon
                className={cn("h-3 w-3", wsStatus === "reconnecting" && "animate-spin")}
              />
              <span className="hidden md:inline">{statusMeta.label}</span>
              <span className="md:hidden">{statusMeta.shortLabel}</span>
            </button>
          )}

          {user?.role === "admin" && (
            <Link
              href="/admin"
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full border px-2.5 sm:px-3 py-1 text-xs font-semibold transition",
                pathname === "/admin"
                  ? "bg-kb-champagne text-[#6B531B] border-kb-gold/60"
                  : "bg-kb-champagne/60 text-[#7D6021] border-kb-gold/40 hover:bg-kb-champagne"
              )}
            >
              <Shield className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Admin</span>
            </Link>
          )}

          {user ? (
            <div className="flex items-center gap-2 pl-2 border-l border-kb-border">
              <div
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-kb-forest to-kb-emerald text-[11px] font-bold text-white ring-2 ring-kb-champagne"
                title={`${user.name} (${user.role})`}
              >
                {getInitials(user.name)}
              </div>
              <div className="hidden xl:flex flex-col leading-tight">
                <span className="text-xs font-semibold text-kb-text max-w-[110px] truncate">
                  {user.name}
                </span>
                <span className="text-[10px] uppercase tracking-wider text-kb-emerald font-semibold">
                  {user.role}
                </span>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={logout}
                aria-label="Sign out"
                title="Sign out"
                className="px-2"
              >
                <LogOut className="h-4 w-4" />
              </Button>
            </div>
          ) : (
            <div className="flex items-center gap-1.5">
              <Link href="/login">
                <Button variant="ghost" size="sm">
                  Login
                </Button>
              </Link>
              <Link href="/signup">
                <Button variant="primary" size="sm" className="rounded-full">
                  Sign up
                </Button>
              </Link>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
