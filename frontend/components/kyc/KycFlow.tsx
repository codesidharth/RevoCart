"use client";

/**
 * The whole KYC experience in one component. Used by:
 *   - the full page      app/kyc/page.tsx              (variant="page")
 *   - the popup          components/kyc/KycModal.tsx   (variant="modal")
 *
 * It loads the user's KYC status, shows the right state (form / under review / approved / rejected),
 * and while the status is PENDING it checks again every 6 seconds so approval shows up by itself.
 */
import { BadgeCheck, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Card";
import { useAuth } from "@/hooks/useAuth";
import { api } from "@/lib/api";
import type { KycStatus, KycStatusResponse } from "@/lib/types";
import { timeAgo } from "@/lib/utils";

import { DOCS, KycForm } from "./KycForm";
import { KycTimeline } from "./KycTimeline";

const POLL_MS = 6000;

export function useKycStatus(active: boolean, onChange?: (status: KycStatus) => void) {
  const refreshUser = useAuth((s) => s.refreshUser);
  const [data, setData] = useState<KycStatusResponse | null>(null);
  const last = useRef<KycStatus | null>(null);
  const cb = useRef(onChange);
  cb.current = onChange;

  const load = useCallback(async () => {
    try {
      const res = await api.get<KycStatusResponse>("/api/kyc/status/");
      setData(res.data);
      if (last.current !== res.data.status) {
        // keep navbar badge / profile in sync whenever the status changes
        if (last.current !== null) await refreshUser();
        last.current = res.data.status;
        cb.current?.(res.data.status);
      }
      return res.data;
    } catch {
      return null;
    }
  }, [refreshUser]);

  useEffect(() => {
    if (!active) return;
    last.current = null;
    load();
  }, [active, load]);

  useEffect(() => {
    if (!active || data?.status !== "PENDING") return;
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [active, data?.status, load]);

  return { data, setData, reload: load };
}

export function KycFlow({ variant, data, setData, onDone }: { variant: "page" | "modal"; data: KycStatusResponse | null; setData: (s: KycStatusResponse) => void; onDone?: () => void }) {
  const refreshUser = useAuth((s) => s.refreshUser);

  if (!data) return <div className="space-y-3"><Skeleton className="h-10" /><Skeleton className="h-40" /></div>;
  const status = data.status;

  return (
    <div className="space-y-7">
      {variant === "page" && <KycTimeline status={status} />}

      {status === "REJECTED" && (
        <div className="flex gap-3 rounded-[10px] border border-signal-bad/40 bg-signal-bad/[0.07] p-4 text-sm" role="alert">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-signal-bad" />
          <div>
            <p className="font-medium text-bone-50">Your last upload was rejected.</p>
            <p className="mt-1 text-bone-300">&ldquo;{data.rejection_reason || "Please upload a clearer document."}&rdquo;</p>
            <p className="mt-2 text-bone-500">Fix the issue and submit again below.</p>
          </div>
        </div>
      )}

      {(status === "NOT_SUBMITTED" || status === "REJECTED") && (
        <KycForm
          onSubmitted={async (s) => {
            setData(s);
            await refreshUser();
          }}
        />
      )}

      {status === "PENDING" && (
        <div className="space-y-5">
          <div className="rounded-[10px] border border-white/10 bg-ink-800/60 p-5">
            <p className="label text-signal-warn">Under review</p>
            <p className="headline mt-3 text-[32px]">A person is looking at your file.</p>
            <p className="mt-3 text-sm leading-relaxed text-bone-500">Reviews usually take a few minutes. You can close this and keep browsing; this updates by itself the moment you&apos;re approved.</p>
          </div>
          <dl className="divide-y divide-white/10 border-y border-white/10 text-sm">
            <Row k="Document" v={data.document_type ? DOCS[data.document_type].label : "-"} />
            <Row k="Number" v={data.document_number_masked ?? "-"} mono />
            <Row k="Submitted" v={data.created_at ? timeAgo(data.created_at) : "-"} />
          </dl>
        </div>
      )}

      {status === "APPROVED" && (
        <div className="space-y-5">
          <div className="rounded-[10px] border border-volt/30 bg-volt/[0.05] p-5">
            <p className="label flex items-center gap-2 text-volt">
              <BadgeCheck className="h-4 w-4" /> Verified
            </p>
            <p className="headline mt-3 text-[36px]">
              You&apos;re cleared to <em className="text-volt">trade.</em>
            </p>
            <p className="mt-3 text-sm text-bone-500">Buying, selling, repairs and your wallet are now unlocked.</p>
          </div>
          {variant === "page" ? (
            <div className="flex flex-wrap gap-3">
              <Link href="/profile"><Button>Go to my profile</Button></Link>
              <Link href="/buy"><Button variant="secondary">Browse devices</Button></Link>
            </div>
          ) : (
            <Button onClick={onDone}>Continue</Button>
          )}
        </div>
      )}
    </div>
  );
}

function Row({ k, v, mono }: { k: string; v: string; mono?: boolean }) {
  return (
    <div className="flex items-center justify-between py-3">
      <dt className="label">{k}</dt>
      <dd className={mono ? "font-mono text-bone-50" : "text-bone-50"}>{v}</dd>
    </div>
  );
}
