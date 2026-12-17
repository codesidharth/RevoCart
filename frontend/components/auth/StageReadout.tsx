"use client";

import { Scramble } from "@/components/ui/Scramble";
import { useScene, type Mood } from "@/components/three/sceneStore";
import { cn } from "@/lib/utils";

const SESSION: Record<Mood, string> = {
  idle: "LOCKED",
  focus: "AUTHENTICATING",
  otp: "AWAITING CODE",
  success: "ESTABLISHED",
  error: "REJECTED",
  pending: "UNDER REVIEW",
};

/** Live spec-sheet next to the 3D device. It is driven by the same mood as the phone's screen. */
export function StageReadout() {
  const mood = useScene((s) => s.mood);
  const rows: Array<[string, string]> = [
    ["SESSION", SESSION[mood]],
    ["TRANSPORT", "TLS 1.3"],
    ["ACCESS TOKEN", "15 MIN"],
    ["REFRESH", "HTTPONLY · 7 DAYS"],
  ];
  return (
    <dl className="w-full max-w-sm border-t border-white/10">
      {rows.map(([k, v]) => (
        <div key={k} className="flex items-center justify-between border-b border-white/10 py-2.5">
          <dt className="label">{k}</dt>
          <dd className={cn("font-mono text-xs tracking-wider", k === "SESSION" && mood === "success" ? "text-volt" : k === "SESSION" && mood === "error" ? "text-signal-bad" : "text-bone-100")}>
            <Scramble text={v} />
          </dd>
        </div>
      ))}
    </dl>
  );
}
