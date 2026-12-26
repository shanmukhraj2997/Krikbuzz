"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { WS_BASE_URL } from "@/services/api";
import type { BallEvent, ChatMessage, WsIncomingEvent } from "@/types/cricket";

export type ConnectionStatus = "connecting" | "connected" | "reconnecting" | "offline";

interface UseMatchSocketOptions {
  matchId: string;
  initialSince?: number;
  onBall?: (ball: BallEvent) => void;
  onCommentary?: (seq: number, text: string, status: string) => void;
  onChat?: (msg: ChatMessage) => void;
  onLeaderboardUpdate?: () => void;
}

export function useMatchSocket({
  matchId,
  initialSince = 0,
  onBall,
  onCommentary,
  onChat,
  onLeaderboardUpdate,
}: UseMatchSocketOptions) {
  const [status, setStatus] = useState<ConnectionStatus>("connecting");
  const lastSeqRef = useRef<number>(initialSince);
  const reconnectAttemptRef = useRef<number>(0);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const manualCloseRef = useRef<boolean>(false);

  const callbacksRef = useRef({ onBall, onCommentary, onChat, onLeaderboardUpdate });
  callbacksRef.current = { onBall, onCommentary, onChat, onLeaderboardUpdate };

  const syncLastSeq = useCallback((seq: number) => {
    if (seq > lastSeqRef.current) {
      lastSeqRef.current = seq;
    }
  }, []);

  const connect = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      return;
    }
    manualCloseRef.current = false;
    setStatus(reconnectAttemptRef.current > 0 ? "reconnecting" : "connecting");

    const since = lastSeqRef.current;
    const url = `${WS_BASE_URL}/ws?matchId=${encodeURIComponent(matchId)}&since=${since}`;
    const socket = new WebSocket(url);
    wsRef.current = socket;

    socket.onopen = () => {
      reconnectAttemptRef.current = 0;
      setStatus("connected");
    };

    socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as WsIncomingEvent;
        if (data.type === "ball") {
          // Deduplicate strictly by sequence number on the client too
          if (data.seq <= lastSeqRef.current) return;
          lastSeqRef.current = data.seq;
          callbacksRef.current.onBall?.(data);
        } else if (data.type === "commentary") {
          callbacksRef.current.onCommentary?.(
            data.seq,
            data.ai_commentary,
            data.commentary_status
          );
        } else if (data.type === "chat") {
          callbacksRef.current.onChat?.(data.message);
        } else if (data.type === "leaderboard_update") {
          callbacksRef.current.onLeaderboardUpdate?.();
        }
      } catch {
        // Ignore malformed payloads safely
      }
    };

    socket.onerror = () => {
      setStatus("reconnecting");
    };

    socket.onclose = () => {
      wsRef.current = null;
      if (manualCloseRef.current) {
        setStatus("offline");
        return;
      }
      const attempt = reconnectAttemptRef.current + 1;
      reconnectAttemptRef.current = attempt;
      setStatus("reconnecting");
      // Exponential backoff capped at 5s for fast live recovery
      const delay = Math.min(5000, 500 * Math.pow(1.6, Math.min(attempt, 6)));
      timerRef.current = setTimeout(connect, delay);
    };
  }, [matchId]);

  useEffect(() => {
    lastSeqRef.current = initialSince;
    reconnectAttemptRef.current = 0;
  }, [matchId, initialSince]);

  useEffect(() => {
    connect();
    const heartbeat = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send("ping");
      }
    }, 20000);

    return () => {
      manualCloseRef.current = true;
      clearInterval(heartbeat);
      if (timerRef.current) clearTimeout(timerRef.current);
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [connect]);

  const reconnectNow = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current);
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    reconnectAttemptRef.current = 0;
    connect();
  }, [connect]);

  return { status, lastSeqRef, syncLastSeq, reconnectNow };
}
