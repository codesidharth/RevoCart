"use client";

import { Check, FileText, ImageIcon, UploadCloud, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { api, getErrorMessage, getFieldErrors } from "@/lib/api";
import type { KycDocType, KycStatusResponse } from "@/lib/types";
import { cn } from "@/lib/utils";

/**
 * ID rules. These mirror backend/apps/kyc/validators.py - the backend is the source of truth,
 * this copy only gives instant feedback. If you change one, change the other.
 */
export const DOCS: Record<KycDocType, { label: string; short: string; example: string; re: RegExp; max: number; hint: string }> = {
  AADHAAR: { label: "Aadhaar", short: "12 digits", example: "2345 6789 1234", re: /^[2-9][0-9]{11}$/, max: 12, hint: "We store it masked as XXXX-XXXX-1234. The full number is never saved." },
  PAN: { label: "PAN", short: "ABCDE1234F", example: "ABCDE1234F", re: /^[A-Z]{5}[0-9]{4}[A-Z]$/, max: 10, hint: "10 characters: 5 letters, 4 digits, 1 letter." },
  DRIVING_LICENSE: { label: "Driving licence", short: "KA01 + 11 digits", example: "KA0120110012345", re: /^[A-Z]{2}[0-9]{13}$/, max: 15, hint: "State code followed by 13 digits, no spaces." },
  VOTER_ID: { label: "Voter ID", short: "ABC1234567", example: "ABC1234567", re: /^[A-Z]{3}[0-9]{7}$/, max: 10, hint: "3 letters followed by 7 digits." },
};

const MAX_BYTES = 5 * 1024 * 1024;

/** Turn what the user typed into the form we validate/send: Aadhaar -> digits only, others -> UPPERCASE letters+digits */
const clean = (v: string) => v.replace(/[\s-]/g, "").toUpperCase();

function format(type: KycDocType, raw: string) {
  const c = clean(raw).replace(type === "AADHAAR" ? /\D/g : /[^A-Z0-9]/g, "").slice(0, DOCS[type].max);
  return type === "AADHAAR" ? c.replace(/(\d{4})(?=\d)/g, "$1 ") : c;
}

function checkFile(f: File): string | null {
  if (!/\.(jpe?g|png|pdf)$/i.test(f.name)) return "Use a JPG, PNG or PDF file.";
  if (f.size > MAX_BYTES) return "That file is over 5 MB. Try a smaller photo.";
  if (f.size === 0) return "That file is empty.";
  return null;
}

export function KycForm({ onSubmitted }: { onSubmitted: (s: KycStatusResponse) => void }) {
  const [type, setType] = useState<KycDocType>("AADHAAR");
  const [number, setNumber] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [touched, setTouched] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);
  const picker = useRef<HTMLInputElement>(null);

  const doc = DOCS[type];
  const numberValid = doc.re.test(clean(number));
  const numberError = touched && number && !numberValid ? `That doesn't look like a valid ${doc.label} number. Example: ${doc.example}` : undefined;
  const canSubmit = numberValid && !!file && !fileError && progress === null;

  // thumbnail for image uploads (and cleanup so we don't leak memory)
  useEffect(() => {
    if (!file || !file.type.startsWith("image/")) {
      setPreview(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const pick = (f: File | undefined | null) => {
    if (!f) return;
    const err = checkFile(f);
    setFileError(err);
    setFile(err ? null : f);
  };

  const switchType = (t: KycDocType) => {
    setType(t);
    setNumber((n) => format(t, n));
    setTouched(false);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setTouched(true);
    setServerError(null);
    if (!canSubmit || !file) return;
    const body = new FormData();
    body.append("document_type", type);
    body.append("document_number", clean(number));
    body.append("document_file", file);
    setProgress(0);
    try {
      const { data } = await api.post<KycStatusResponse>("/api/kyc/submit/", body, {
        onUploadProgress: (ev) => setProgress(ev.total ? Math.round((ev.loaded / ev.total) * 100) : 50),
      });
      toast.success("Submitted. A reviewer will look at it shortly.");
      onSubmitted(data);
    } catch (err) {
      const f = getFieldErrors(err);
      setServerError(f.document_number ?? f.document_file ?? f.document_type ?? f.non_field_errors ?? getErrorMessage(err));
      setProgress(null);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-6" noValidate>
      <fieldset>
        <legend className="label mb-2.5">ID type</legend>
        <div className="grid grid-cols-2 gap-2">
          {(Object.keys(DOCS) as KycDocType[]).map((t) => (
            <label
              key={t}
              className={cn(
                "focus-within:ring-2 focus-within:ring-volt cursor-pointer rounded-[10px] border px-3.5 py-3 transition-colors",
                type === t ? "border-volt bg-volt/[0.06]" : "border-white/10 hover:border-white/25",
              )}
            >
              <input type="radio" name="doc" value={t} checked={type === t} onChange={() => switchType(t)} className="sr-only" />
              <span className={cn("block text-sm font-medium", type === t ? "text-bone-50" : "text-bone-300")}>{DOCS[t].label}</span>
              <span className="mt-0.5 block font-mono text-[11px] text-bone-500">{DOCS[t].short}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <Input
        label={`${doc.label} number`}
        value={number}
        onChange={(e) => setNumber(format(type, e.target.value))}
        onBlur={() => setTouched(true)}
        placeholder={doc.example}
        autoComplete="off"
        spellCheck={false}
        inputMode={type === "AADHAAR" ? "numeric" : "text"}
        className="font-mono tracking-wider"
        error={numberError}
        hint={doc.hint}
      />

      <div>
        <span className="label mb-2.5 block">Photo or PDF of the ID</span>
        {file ? (
          <div className="flex items-center gap-4 rounded-[10px] border border-white/15 bg-ink-800 p-3">
            <div className="grid h-16 w-16 shrink-0 place-items-center overflow-hidden rounded-lg bg-ink-950">
              {preview ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={preview} alt="Preview of the selected ID" className="h-full w-full object-cover" />
              ) : (
                <FileText className="h-6 w-6 text-bone-500" />
              )}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm text-bone-50">{file.name}</p>
              <p className="font-mono text-[11px] text-bone-500">{(file.size / 1024).toFixed(0)} KB</p>
            </div>
            <button type="button" onClick={() => { setFile(null); if (picker.current) picker.current.value = ""; }} aria-label="Remove file" className="focus-ring grid h-9 w-9 place-items-center rounded-lg text-bone-500 hover:bg-white/5 hover:text-bone-50">
              <X className="h-4 w-4" />
            </button>
          </div>
        ) : (
          <label
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => { e.preventDefault(); setDragging(false); pick(e.dataTransfer.files?.[0]); }}
            className={cn(
              "focus-within:ring-2 focus-within:ring-volt flex cursor-pointer flex-col items-center gap-2.5 rounded-[10px] border border-dashed px-4 py-8 text-center transition-colors",
              dragging ? "border-volt bg-volt/[0.06]" : "border-white/20 bg-ink-800/50 hover:border-white/40",
            )}
          >
            <span className="grid h-11 w-11 place-items-center rounded-full border border-white/15">
              {dragging ? <ImageIcon className="h-5 w-5 text-volt" /> : <UploadCloud className="h-5 w-5 text-bone-300" />}
            </span>
            <span className="text-sm text-bone-100">
              Drop your file here or <span className="text-volt">browse</span>
            </span>
            <span className="font-mono text-[11px] text-bone-500">JPG Â· PNG Â· PDF Â· max 5 MB</span>
            <input ref={picker} type="file" accept=".jpg,.jpeg,.png,.pdf" className="sr-only" onChange={(e) => pick(e.target.files?.[0])} />
          </label>
        )}
        {fileError && <p role="alert" className="mt-2 text-[13px] text-signal-bad">{fileError}</p>}
        {touched && !file && !fileError && <p role="alert" className="mt-2 text-[13px] text-signal-bad">Add a photo or PDF of your ID.</p>}
      </div>

      {serverError && (
        <p role="alert" className="rounded-[10px] border border-signal-bad/40 bg-signal-bad/[0.07] p-3.5 text-sm text-bone-100">
          {serverError}
        </p>
      )}

      <div>
        <Button type="submit" size="lg" className="w-full" disabled={!canSubmit && progress === null} loading={progress !== null}>
          {progress !== null ? `Uploading ${progress}%` : "Submit for review"}
        </Button>
        {progress !== null && (
          <div className="mt-3 h-[3px] overflow-hidden rounded-full bg-white/10" aria-hidden>
            <div className="h-full bg-volt transition-[width] duration-200" style={{ width: `${progress}%` }} />
          </div>
        )}
      </div>
    </form>
  );
}

