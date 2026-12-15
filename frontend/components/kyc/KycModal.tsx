"use client";

/**
 * The just-in-time KYC gatekeeper (spec: 2-minute KYC, no camera, no selfie).
 * Mounted once in AppShell. Opened by:  useAuth().requireKYC(cb)  |  a 403 "kyc_required" from the API
 * Flow: choose ID type -> type ID number -> upload 1 photo/PDF -> "under review" -> auto-detects approval.
 */
import { zodResolver } from "@hookform/resolvers/zod";
import { BadgeCheck, Clock, FileUp, ShieldAlert } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { useAuth } from "@/hooks/useAuth";
import { api, getErrorMessage } from "@/lib/api";
import type { KycDocType, KycStatusResponse } from "@/lib/types";
import { cn } from "@/lib/utils";

// Same patterns as backend/apps/kyc/validators.py (the backend is still the source of truth)
const PATTERNS: Record<KycDocType, { re: RegExp; example: string; label: string }> = {
  AADHAAR: { re: /^[2-9][0-9]{11}$/, example: "2345 6789 1234", label: "Aadhaar" },
  PAN: { re: /^[A-Z]{5}[0-9]{4}[A-Z]$/, example: "ABCDE1234F", label: "PAN" },
  DRIVING_LICENSE: { re: /^[A-Z]{2}[0-9]{13}$/, example: "KA0120110012345", label: "Driving licence" },
  VOTER_ID: { re: /^[A-Z]{3}[0-9]{7}$/, example: "ABC1234567", label: "Voter ID" },
};
const clean = (v: string) => v.replace(/[\s-]/g, "").toUpperCase();

const schema = z
  .object({
    document_type: z.enum(["AADHAAR", "PAN", "DRIVING_LICENSE", "VOTER_ID"]),
    document_number: z.string().min(1, "Enter your ID number"),
    file: z
      .custom<FileList>((v) => typeof FileList !== "undefined" && v instanceof FileList && v.length > 0, "Upload a photo or PDF of your ID")
      .refine((v) => !v?.[0] || v[0].size <= 5 * 1024 * 1024, "File must be under 5 MB")
      .refine((v) => !v?.[0] || /\.(jpe?g|png|pdf)$/i.test(v[0].name), "Use a JPG, PNG or PDF"),
  })
  .superRefine((val, ctx) => {
    const p = PATTERNS[val.document_type];
    if (val.document_number && !p.re.test(clean(val.document_number))) {
      ctx.addIssue({ code: "custom", path: ["document_number"], message: `Invalid ${p.label} number. Example: ${p.example}` });
    }
  });
type FormValues = z.infer<typeof schema>;

export function KycModal() {
  const { user, kycModalOpen, closeKycModal, refreshUser, pendingAction } = useAuth();
  const [serverStatus, setServerStatus] = useState<KycStatusResponse | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const ranPending = useRef(false);

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { document_type: "AADHAAR", document_number: "" },
  });
  const docType = form.watch("document_type");
  const fileList = form.watch("file");

  // Load the latest KYC status whenever the modal opens
  useEffect(() => {
    if (!kycModalOpen) return;
    ranPending.current = false;
    api.get<KycStatusResponse>("/api/kyc/status/").then((r) => setServerStatus(r.data)).catch(() => undefined);
  }, [kycModalOpen]);

  const status = serverStatus?.status ?? user?.kyc_status ?? "NOT_SUBMITTED";

  // While "under review", poll every 5 s so the user sees approval instantly
  useEffect(() => {
    if (!kycModalOpen || status !== "PENDING") return;
    const t = setInterval(async () => {
      const u = await refreshUser();
      if (u && u.kyc_status !== "PENDING") {
        const r = await api.get<KycStatusResponse>("/api/kyc/status/");
        setServerStatus(r.data);
      }
    }, 5000);
    return () => clearInterval(t);
  }, [kycModalOpen, status, refreshUser]);

  // Approved -> run the action the user was trying to do (e.g. checkout)
  useEffect(() => {
    if (kycModalOpen && status === "APPROVED" && pendingAction && !ranPending.current) {
      ranPending.current = true;
      toast.success("KYC approved. Continuing...");
      closeKycModal();
      useAuth.setState({ pendingAction: null });
      pendingAction();
    }
  }, [kycModalOpen, status, pendingAction, closeKycModal]);

  const onSubmit = async (v: FormValues) => {
    setSubmitting(true);
    try {
      const body = new FormData();
      body.append("document_type", v.document_type);
      body.append("document_number", clean(v.document_number));
      body.append("document_file", v.file[0]);
      const { data } = await api.post<KycStatusResponse>("/api/kyc/submit/", body);
      setServerStatus(data);
      await refreshUser();
      form.reset({ document_type: "AADHAAR", document_number: "" });
      toast.success("Submitted! We'll review it shortly.");
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const showForm = status === "NOT_SUBMITTED" || status === "REJECTED";

  return (
    <Modal
      open={kycModalOpen}
      onClose={closeKycModal}
      title={showForm ? "Quick verification (2 min)" : status === "APPROVED" ? "You're verified" : "Under review"}
      description={showForm ? "Needed to buy, sell, book repairs or use wallet funds. No selfie or camera needed." : undefined}
    >
      {status === "REJECTED" && (
        <div className="mb-5 flex gap-3 rounded-xl border border-red-400/20 bg-red-500/10 p-4 text-sm text-red-200">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" />
          <p>
            <span className="font-semibold">Your last upload was rejected.</span>{" "}
            {serverStatus?.rejection_reason || "Please upload a clearer document."}
          </p>
        </div>
      )}

      {showForm && (
        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-5" noValidate>
          <fieldset>
            <legend className="mb-2 text-sm font-medium text-slate-300">ID type</legend>
            <div className="grid grid-cols-2 gap-2">
              {(Object.keys(PATTERNS) as KycDocType[]).map((t) => (
                <label
                  key={t}
                  className={cn(
                    "cursor-pointer rounded-xl border px-3 py-2.5 text-center text-sm transition-all",
                    docType === t ? "border-brand-400 bg-brand-500/15 text-white shadow-glow" : "border-white/10 text-slate-400 hover:border-white/25",
                  )}
                >
                  <input type="radio" value={t} className="sr-only" {...form.register("document_type")} />
                  {PATTERNS[t].label}
                </label>
              ))}
            </div>
          </fieldset>

          <Input
            label={`${PATTERNS[docType].label} number`}
            placeholder={PATTERNS[docType].example}
            autoComplete="off"
            error={form.formState.errors.document_number?.message}
            hint={docType === "AADHAAR" ? "Stored masked as XXXX-XXXX-1234. We never keep the full number." : undefined}
            {...form.register("document_number")}
          />

          <div>
            <span className="mb-1.5 block text-sm font-medium text-slate-300">Photo or PDF of the ID</span>
            <label className="focus-within:ring-2 focus-within:ring-brand-400 flex cursor-pointer flex-col items-center gap-2 rounded-xl border border-dashed border-white/20 bg-white/[0.03] px-4 py-6 text-center transition-colors hover:border-brand-400/60 hover:bg-white/[0.06]">
              <FileUp className="h-6 w-6 text-brand-300" />
              <span className="text-sm text-slate-300">{fileList?.[0]?.name ?? "Click to choose a file (JPG, PNG, PDF - max 5 MB)"}</span>
              <input type="file" accept=".jpg,.jpeg,.png,.pdf" className="sr-only" {...form.register("file")} />
            </label>
            {form.formState.errors.file && <p className="mt-1.5 text-xs text-red-400">{String(form.formState.errors.file.message)}</p>}
          </div>

          <Button type="submit" size="lg" className="w-full" loading={submitting}>
            Submit for verification
          </Button>
        </form>
      )}

      {status === "PENDING" && (
        <StateBlock icon={<Clock className="h-10 w-10 text-amber-300" />} title="We're reviewing your document" body="This usually takes a few minutes. You can close this window - we'll let you continue as soon as you're approved." />
      )}
      {status === "APPROVED" && (
        <StateBlock icon={<BadgeCheck className="h-10 w-10 text-emerald-300" />} title="KYC verified" body="You can now buy, sell, book repairs and use your wallet.">
          <Button onClick={closeKycModal} className="mt-5">Continue</Button>
        </StateBlock>
      )}
    </Modal>
  );
}

function StateBlock({ icon, title, body, children }: { icon: React.ReactNode; title: string; body: string; children?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center py-4 text-center">
      <div className="mb-4 grid h-20 w-20 place-items-center rounded-full bg-white/5">{icon}</div>
      <p className="text-lg font-semibold text-white">{title}</p>
      <p className="mt-1 max-w-sm text-sm text-slate-400">{body}</p>
      {children}
    </div>
  );
}
