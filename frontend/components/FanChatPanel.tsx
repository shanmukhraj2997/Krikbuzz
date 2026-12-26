"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { MessageSquare, Send, ShieldAlert } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { Badge, Button, Card, Input } from "@/components/ui/primitives";
import { ApiError, api } from "@/services/api";
import type { ChatMessage } from "@/types/cricket";
import { cn, formatTime } from "@/lib/utils";

interface FanChatPanelProps {
  matchId: string;
  messages: ChatMessage[];
  onMessagePosted: (msg: ChatMessage) => void;
  wsConnected?: boolean;
}

export function FanChatPanel({
  matchId,
  messages,
  onMessagePosted,
  wsConnected = true,
}: FanChatPanelProps) {
  const { user } = useAuth();
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const [error, setError] = useState<{ kind: "rate" | "mod" | "gen"; msg: string } | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const id = setInterval(() => {
      setCooldown((c) => Math.max(0, c - 1));
    }, 1000);
    return () => clearInterval(id);
  }, [cooldown]);

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    const cleaned = text.trim();
    if (!cleaned || !user || cooldown > 0) return;
    setError(null);
    setSending(true);
    try {
      const msg = await api.postChat(matchId, cleaned);
      onMessagePosted(msg);
      setText("");
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 429) {
          setCooldown(10);
          setError({ kind: "rate", msg: err.message });
        } else if (err.status === 422) {
          setError({ kind: "mod", msg: err.message });
        } else {
          setError({ kind: "gen", msg: err.message });
        }
      } else {
        setError({ kind: "gen", msg: "Failed to send message." });
      }
    } finally {
      setSending(false);
    }
  }

  return (
    <Card className="flex flex-col overflow-hidden">
      <div className="flex items-center justify-between border-b border-kb-border px-5 py-3.5 bg-white">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-kb-mint text-kb-emerald">
            <MessageSquare className="h-4 w-4" />
          </div>
          <div>
            <h3 className="font-display text-sm font-bold text-kb-text leading-tight">
              Fan Chat
            </h3>
            <p className="text-[10px] text-kb-muted flex items-center gap-1 mt-0.5">
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  wsConnected ? "bg-kb-success" : "bg-kb-gold"
                )}
              />
              {wsConnected ? "Live community" : "Reconnecting…"}
            </p>
          </div>
        </div>
        <Badge variant="emerald">AI Moderated</Badge>
      </div>

      <div className="feed-scroll h-64 overflow-y-auto px-4 py-3.5 space-y-3 bg-kb-bg/45">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center px-4">
            <MessageSquare className="h-6 w-6 text-kb-emerald/45 mb-2" />
            <p className="text-xs font-medium text-kb-text">Quiet in the stands</p>
            <p className="text-[11px] text-kb-muted mt-0.5">
              Be the first to react to the latest delivery!
            </p>
          </div>
        ) : (
          messages.map((m) => {
            const isMine = user?.id === m.user_id;
            return (
              <div
                key={m.id}
                className={cn("flex flex-col", isMine ? "items-end" : "items-start")}
              >
                <div className="flex items-center gap-1.5 mb-0.5 px-1">
                  <span className="text-[11px] font-semibold text-kb-text">
                    {m.user_name}
                  </span>
                  <span className="text-[10px] text-kb-muted">{formatTime(m.created_at)}</span>
                </div>
                <div
                  className={cn(
                    "max-w-[86%] rounded-2xl px-3.5 py-2 text-xs leading-relaxed break-words shadow-[0_1px_2px_rgba(22,75,53,0.05)]",
                    isMine
                      ? "bg-kb-emerald text-white rounded-tr-sm"
                      : "bg-kb-mint text-kb-text border border-kb-border rounded-tl-sm"
                  )}
                >
                  {m.text}
                </div>
              </div>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>

      {error && (
        <div
          role="alert"
          className={cn(
            "mx-3 my-2 rounded-xl border px-3 py-2 text-[11px] font-medium flex items-start gap-2",
            error.kind === "mod"
              ? "border-kb-wicket/30 bg-[#FDF1F0] text-kb-wicket"
              : "border-[#E3C174] bg-kb-champagne text-[#6B531B]"
          )}
        >
          <ShieldAlert className="h-3.5 w-3.5 shrink-0 mt-0.5" />
          <span>
            {error.msg}
            {cooldown > 0 && ` (${cooldown}s)`}
          </span>
        </div>
      )}

      <div className="border-t border-kb-border bg-white p-3 space-y-1.5">
        {user ? (
          <>
            <form onSubmit={handleSend} className="flex items-center gap-2">
              <Input
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder={cooldown > 0 ? `Cooldown ${cooldown}s…` : "Join the match conversation…"}
                maxLength={500}
                disabled={sending || cooldown > 0}
                aria-label="Chat message"
                className="rounded-full"
              />
              <Button
                type="submit"
                variant="primary"
                size="md"
                disabled={sending || cooldown > 0 || !text.trim()}
                aria-label="Send chat message"
                className="shrink-0 rounded-full px-3.5"
              >
                <Send className="h-4 w-4" />
              </Button>
            </form>
            <div className="flex items-center justify-between text-[10px] text-kb-muted px-2">
              <span>Max 5 messages per 10 seconds</span>
              <span className="font-mono">{text.length}/500</span>
            </div>
          </>
        ) : (
          <Link href="/login" className="block">
            <Button variant="secondary" size="md" className="w-full rounded-full">
              Sign in to join fan chat
            </Button>
          </Link>
        )}
      </div>
    </Card>
  );
}
