"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/** Asks the server for the newest measurements while somebody is looking. */
export function Live({ seconds = 5 }: { seconds?: number }) {
  const router = useRouter();
  useEffect(() => {
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") router.refresh();
    }, seconds * 1000);
    return () => clearInterval(timer);
  }, [router, seconds]);
  return null;
}
