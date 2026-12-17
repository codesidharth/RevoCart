"use client";

import { Check, X } from "lucide-react";

import type { KycStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

type StepState = "done" | "active" | "todo" | "bad";

/** Three-step progress: Submitted -> In review -> Decision. */
export function KycTimeline({ status }: { status: KycStatus }) {
  const steps: Array<{ label: string; state: StepState }> = [
    { label: status === "NOT_SUBMITTED" ? "Upload ID" : "Submitted", state: status === "NOT_SUBMITTED" ? "active" : "done" },
    { label: "In review", state: status === "NOT_SUBMITTED" ? "todo" : status === "PENDING" ? "active" : "done" },
    { label: status === "REJECTED" ? "Rejected" : status === "APPROVED" ? "Approved" : "Decision", state: status === "APPROVED" ? "done" : status === "REJECTED" ? "bad" : "todo" },
  ];

  return (
    <ol className="flex items-center" aria-label="Verification progress">
      {steps.map((s, i) => (
        <li key={s.label} className={cn("flex items-center", i < steps.length - 1 && "flex-1")}>
          <div className="flex items-center gap-2.5">
            <span
              className={cn(
                "relative grid h-6 w-6 shrink-0 place-items-center rounded-full border text-[10px] font-mono",
                s.state === "done" && "border-volt bg-volt text-volt-ink",
                s.state === "active" && "border-volt text-volt",
                s.state === "todo" && "border-white/15 text-bone-700",
                s.state === "bad" && "border-signal-bad bg-signal-bad text-ink-950",
              )}
            >
              {s.state === "done" ? <Check className="h-3.5 w-3.5" strokeWidth={3} /> : s.state === "bad" ? <X className="h-3.5 w-3.5" strokeWidth={3} /> : i + 1}
              {s.state === "active" && status === "PENDING" && <span className="absolute inset-0 animate-ping rounded-full border border-volt/60" />}
            </span>
            {/* on phones only the current step keeps its label, so the row can never be wider than the screen */}
            <span className={cn("label", s.state === "active" || s.state === "bad" || i === steps.length - 1 ? "inline" : "hidden sm:inline", s.state === "todo" ? "text-bone-700" : s.state === "bad" ? "text-signal-bad" : "text-bone-100")}>{s.label}</span>
          </div>
          {i < steps.length - 1 && <span className={cn("mx-3 h-px flex-1", steps[i + 1].state === "todo" ? "bg-white/10" : "bg-volt/60")} />}
        </li>
      ))}
    </ol>
  );
}
