"use client";

import React, { useEffect, useRef, useState } from "react";
import { Bot, Send, Sparkles, Trash2 } from "lucide-react";
import { Badge, Button, Card, Input } from "@/components/ui/primitives";
import { ApiError, api } from "@/services/api";
import { cn } from "@/lib/utils";

const SUGGESTED = [
  "Who is the top scorer?",
  "What is the current run rate?",
  "How many wickets have fallen?",
  "What happened in the last over?",
];

interface AskTurn {
  id: number;
  role: "user" | "assistant" | "error";
  text: string;
}

const GREETING: AskTurn = {
  id: 0,
  role: "assistant",
  text: "Krikbuzz AI — Your intelligent companion for every ball. Ask me about live scores, top scorers, bowlers, run rate, or the previous over.",
};

export function AskMatchPanel({ matchId, className }: { matchId: string; className?: string }) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [turns, setTurns] = useState<AskTurn[]>([GREETING]);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns.length, loading]);

  async function ask(q: string) {
    const cleaned = q.trim();
    if (!cleaned || loading) return;
    setQuestion("");
    const userId = Date.now();
    setTurns((prev) => [...prev, { id: userId, role: "user", text: cleaned }]);
    setLoading(true);
    try {
      const res = await api.askMatch(matchId, cleaned);
      setTurns((prev) => [
        ...prev,
        { id: userId + 1, role: "assistant", text: res.answer },
      ]);
    } catch (err) {
      const msg =
        err instanceof ApiError ? err.message : "Could not reach Krikbuzz AI.";
      setTurns((prev) => [...prev, { id: userId + 1, role: "error", text: msg }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card className={cn("flex flex-col overflow-hidden", className)}>
      <div className="h-[2px] w-full gold-hairline" />
      <div className="flex items-center justify-between border-b border-kb-border px-4 py-3.5 bg-white">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-kb-champagne border border-kb-gold/45 text-kb-emerald">
            <Sparkles className="h-4 w-4 text-kb-gold" />
          </div>
          <div>
            <h3 className="font-display text-sm font-extrabold text-kb-emerald leading-tight">
              Krikbuzz AI
            </h3>
            <p className="text-[11px] text-kb-muted">
              Your intelligent companion for every ball.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          <Badge variant="gold" className="text-[10px]">
            Verified
          </Badge>
          {turns.length > 1 && (
            <button
              type="button"
              onClick={() => setTurns([GREETING])}
              title="Clear conversation"
              aria-label="Clear conversation"
              className="text-kb-muted hover:text-kb-forest transition rounded-lg p-1 hover:bg-kb-bg"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Suggested Question Chips */}
      <div className="px-3.5 pt-3 pb-1 flex flex-wrap gap-1.5 bg-kb-bg/50">
        {SUGGESTED.map((s) => (
          <button
            key={s}
            type="button"
            disabled={loading}
            onClick={() => ask(s)}
            className="rounded-full border border-kb-border bg-white px-2.5 py-1 text-[11px] font-medium text-kb-forest hover:border-kb-gold/70 hover:bg-kb-champagne/45 transition disabled:opacity-50"
          >
            {s}
          </button>
        ))}
      </div>

      {/* Conversation Well */}
      <div className="feed-scroll h-60 overflow-y-auto px-4 py-3.5 space-y-3 bg-kb-bg/50">
        {turns.map((t) => (
          <div
            key={t.id}
            className={cn(
              "flex items-start gap-2",
              t.role === "user" ? "justify-end" : "justify-start"
            )}
          >
            {t.role === "assistant" && (
              <div className="h-6 w-6 shrink-0 rounded-full bg-kb-mint border border-kb-emerald/25 flex items-center justify-center mt-0.5">
                <Bot className="h-3.5 w-3.5 text-kb-emerald" />
              </div>
            )}
            <div
              className={cn(
                "max-w-[85%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed shadow-[0_1px_2px_rgba(22,75,53,0.05)]",
                t.role === "user"
                  ? "bg-kb-emerald text-white font-medium rounded-tr-sm"
                  : t.role === "error"
                  ? "bg-[#FDF1F0] text-kb-wicket border border-kb-wicket/30 rounded-tl-sm"
                  : t.text.includes("don't have enough verified information") ||
                    t.text.includes("Please ask me something related to the match")
                  ? "bg-kb-champagne/65 text-[#5E4817] border border-kb-gold/50 rounded-tl-sm"
                  : "bg-white text-kb-text border border-kb-border rounded-tl-sm"
              )}
            >
              {t.text}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex items-center gap-2 pl-8">
            <div className="inline-flex items-center gap-1 rounded-full bg-white border border-kb-border px-3 py-2">
              <span className="h-1.5 w-1.5 rounded-full bg-kb-emerald animate-bounce [animation-delay:-0.2s]" />
              <span className="h-1.5 w-1.5 rounded-full bg-kb-gold animate-bounce [animation-delay:-0.1s]" />
              <span className="h-1.5 w-1.5 rounded-full bg-kb-emerald animate-bounce" />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(question);
        }}
        className="border-t border-kb-border bg-white p-3 flex items-center gap-2"
      >
        <Input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about scorers, wickets, run rate…"
          maxLength={400}
          disabled={loading}
          aria-label="Ask Krikbuzz AI"
          className="rounded-full"
        />
        <Button
          type="submit"
          variant="primary"
          size="md"
          disabled={loading || !question.trim()}
          aria-label="Submit question"
          className="shrink-0 rounded-full px-3.5"
        >
          <Send className="h-4 w-4" />
        </Button>
      </form>
    </Card>
  );
}
