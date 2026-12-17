"use client";

import { Lock } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { AuthGuard } from "@/components/layout/AuthGuard";
import { KycFlow, useKycStatus } from "@/components/kyc/KycFlow";
import { useScene } from "@/components/three/sceneStore";
import { Scene3D } from "@/components/three/Scene3D";
import { Button } from "@/components/ui/Button";
import { api } from "@/lib/api";

const PROMISES = [
  ["No selfie, no camera", "Just a photo or PDF of one ID. About two minutes."],
  ["Stored masked", "Aadhaar is kept as XXXX-XXXX-1234. The full number is never saved."],
  ["Reviewed by a person", "A real reviewer checks it, usually within minutes."],
  ["Only when it matters", "Browse freely. We ask when you buy, sell or book a repair."],
];

export default function KycPage() {
  return (
    <AuthGuard>
      <KycContent />
    </AuthGuard>
  );
}

function KycContent() {
  const setMood = useScene((s) => s.setMood);
  const { data, setData } = useKycStatus(true);

  // The 3D device mirrors the KYC state
  useEffect(() => {
    const s = data?.status;
    setMood(s === "APPROVED" ? "success" : s === "PENDING" ? "pending" : s === "REJECTED" ? "error" : "idle");
  }, [data?.status, setMood]);

  return (
    // Three grid items. On phones they stack as: heading, FORM, promises (the form comes first).
    // On desktop: heading+3D and promises on the left, the form panel spans both rows on the right.
    <div className="container-page grid gap-x-16 gap-y-10 pb-16 pt-6 lg:grid-cols-[1fr_1.05fr]">
      <div className="min-w-0 lg:col-start-1 lg:row-start-1">
        <p className="label text-volt">Identity / KYC</p>
        <h1 className="headline mt-4 text-[56px] sm:text-[72px]">
          Verify once. <em className="text-volt">Trade freely.</em>
        </h1>
        <p className="mt-5 max-w-md text-[17px] leading-relaxed text-bone-500">One quick check keeps every buyer, seller and repair partner on RevoCart real.</p>

        <div className="relative mt-8 hidden h-[400px] overflow-hidden rounded-2xl border border-white/10 lg:block">
          <div
            className="absolute inset-0"
            style={{
              backgroundImage: "linear-gradient(to right, rgba(235,231,223,0.04) 1px, transparent 1px), linear-gradient(to bottom, rgba(235,231,223,0.04) 1px, transparent 1px)",
              backgroundSize: "56px 56px",
            }}
            aria-hidden
          />
          <Scene3D variant="auth" className="absolute inset-0" />
        </div>
      </div>

      <div className="min-w-0 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:pt-3">
        <div className="panel ticks rounded-2xl p-6 sm:p-8">
          <KycFlow variant="page" data={data} setData={setData} />
        </div>
        {/* QA helper: always on in `npm run dev`; in a production build set NEXT_PUBLIC_DEV_TOOLS=1 to show it */}
        {(process.env.NODE_ENV !== "production" || process.env.NEXT_PUBLIC_DEV_TOOLS === "1") && <GateCheck />}
      </div>

      <ul className="min-w-0 divide-y divide-white/10 self-start border-y border-white/10 lg:col-start-1 lg:row-start-2">
        {PROMISES.map(([t, d], i) => (
          <li key={t} className="flex gap-5 py-4">
            <span className="font-mono text-xs text-bone-700">0{i + 1}</span>
            <div>
              <p className="text-[15px] font-medium text-bone-50">{t}</p>
              <p className="mt-0.5 text-sm text-bone-500">{d}</p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Developer/QA helper: calls a view protected by IsKYCApproved so you can see the 403 -> popup behaviour. Hidden in production builds. */
function GateCheck() {
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    try {
      await api.get("/api/kyc/gate-check/");
      toast.success("Gate passed: 200 OK (you are KYC-approved).");
    } catch {
      /* a 403 kyc_required opens the popup via the Axios interceptor */
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="mt-4 flex items-center justify-between gap-4 rounded-[10px] border border-dashed border-white/15 px-4 py-3">
      <p className="font-mono text-[11px] leading-relaxed text-bone-500">
        DEV · GET /api/kyc/gate-check/
        <br />
        Unverified → 403 kyc_required → popup
      </p>
      <Button size="sm" variant="secondary" onClick={run} loading={busy}>
        <Lock className="h-3.5 w-3.5" /> Test gate
      </Button>
    </div>
  );
}
