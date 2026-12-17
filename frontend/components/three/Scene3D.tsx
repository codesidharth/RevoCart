"use client";

import dynamic from "next/dynamic";
import { Component, useEffect, useRef, useState, type ReactNode } from "react";

import { cn } from "@/lib/utils";

import { useScene } from "./sceneStore";

// three.js needs the browser, so it loads only on the client and lazily (keeps the first page load light).
const FloatingScene = dynamic(() => import("./FloatingScene"), { ssr: false });

/** Plain, still version of the device for reduced-motion users or browsers without WebGL. */
function StaticDevice() {
  return (
    <div className="grid h-full w-full place-items-center">
      <div className="relative h-[62%] max-h-[420px] aspect-[1/2.07] rounded-[34px] border border-white/20 bg-ink-900 p-2">
        <div className="grid h-full w-full place-items-center rounded-[27px] border border-white/10 bg-ink-950">
          <span className="label text-volt">Locked</span>
        </div>
      </div>
    </div>
  );
}

class SceneBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? <StaticDevice /> : this.props.children;
  }
}

/**
 * SSR-safe, performance-aware wrapper around the 3D device:
 *  - skips WebGL entirely for prefers-reduced-motion users,
 *  - stops rendering while scrolled out of view or when the tab is hidden,
 *  - falls back to a still image if WebGL fails.
 *
 *   <Scene3D variant="auth" className="absolute inset-0" />
 */
export function Scene3D({ variant = "auth", className }: { variant?: "auth" | "hero"; className?: string }) {
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [visible, setVisible] = useState(true);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setEnabled(!window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }, []);

  // The marketing hero always starts from the idle screen (not whatever mood the last page left behind).
  useEffect(() => {
    if (variant === "hero") useScene.getState().setMood("idle");
  }, [variant]);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const io = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: 0 });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <div ref={box} className={cn("pointer-events-none", className)} aria-hidden>
      {enabled === null ? null : enabled ? (
        <SceneBoundary>
          <FloatingScene variant={variant} active={visible} />
        </SceneBoundary>
      ) : (
        <StaticDevice />
      )}
    </div>
  );
}
