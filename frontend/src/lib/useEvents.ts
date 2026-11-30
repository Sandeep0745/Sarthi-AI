"use client";
import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { AgentEvent } from "./types";

/** Subscribes to the session SSE stream; events are de-duplicated by seq and kept ordered. */
export function useEvents(sessionId: string | null, onSignal?: (e: AgentEvent | "done") => void) {
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [done, setDone] = useState(false);
  const [connError, setConnError] = useState(false);
  const cb = useRef(onSignal);
  useEffect(() => { cb.current = onSignal; }, [onSignal]);

  useEffect(() => {
    setEvents([]); setDone(false); setConnError(false);
    if (!sessionId) return;
    const unsub = api.subscribeEvents(
      sessionId,
      (e) => {
        setConnError(false);
        setEvents((prev) => (prev.some((p) => p.seq === e.seq) ? prev : [...prev, e].sort((a, b) => a.seq - b.seq)));
        cb.current?.(e);
      },
      () => { setDone(true); cb.current?.("done"); },
      () => setConnError(true),
    );
    return unsub;
  }, [sessionId]);
  return { events, done, connError };
}

export const isBlocked = (e: AgentEvent) => e.data?.allowed === false;
