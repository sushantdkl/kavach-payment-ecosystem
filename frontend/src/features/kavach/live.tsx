"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
export function Live({ seconds = 5, controls = false }: { seconds?: number; controls?: boolean }) {
  const router = useRouter();
  const [paused, pause] = useState(false);
  const [pending, refresh] = useTransition();
  useEffect(() => {
    if (paused || pending) return;
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") refresh(() => router.refresh());
    }, seconds * 1000);
    return () => clearInterval(timer);
  }, [router, seconds, paused, pending]);
  if (!controls) return null;
  return (
    <button className="mb-2 min-h-11 rounded-md border border-current px-4 text-sm" onClick={() => pause(!paused)}>
      {paused ? "Resume updates" : "Pause updates"} · {seconds}s
    </button>
  );
}
