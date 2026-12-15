"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";

import { cn } from "@/lib/utils";

// three.js needs the browser, so it is loaded only on the client (ssr: false) and lazily.
const FloatingScene = dynamic(() => import("./FloatingScene"), { ssr: false });

/**
 * SSR-safe, performance-aware wrapper. Skips 3D entirely when the user prefers reduced motion
 * (shows a soft gradient instead), so the site stays fast and accessible.
 */
export function Scene3D({ variant = "auth", className }: { variant?: "auth" | "hero"; className?: string }) {
  const [enabled, setEnabled] = useState(false);

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setEnabled(!reduce);
  }, []);

  return (
    <div className={cn("pointer-events-none", className)} aria-hidden>
      {enabled ? (
        <FloatingScene variant={variant} />
      ) : (
        <div className="h-full w-full bg-radial-fade" />
      )}
    </div>
  );
}
