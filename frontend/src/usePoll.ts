import { useEffect, useRef, useState } from "react";

/** Call fn every intervalMs while enabled. */
export function usePoll(fn: () => void, intervalMs: number, enabled: boolean = true) {
  const saved = useRef(fn);
  saved.current = fn;
  useEffect(() => {
    if (!enabled) return;
    const id = window.setInterval(() => saved.current(), intervalMs);
    return () => window.clearInterval(id);
  }, [intervalMs, enabled]);
}

/** The current time, updated once a second while enabled (for countdowns). */
export function useNow(enabled: boolean = true): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!enabled) return;
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [enabled]);
  return enabled ? now : Date.now();
}
