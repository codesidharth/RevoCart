"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import { getErrorMessage } from "@/lib/api";

const LENGTH = 6;

function VerifyForm() {
  const router = useRouter();
  const email = useSearchParams().get("email") ?? "";
  const { verifyOtp, resendOtp } = useAuth();
  const [digits, setDigits] = useState<string[]>(Array(LENGTH).fill(""));
  const [loading, setLoading] = useState(false);
  const [cooldown, setCooldown] = useState(30);
  const refs = useRef<Array<HTMLInputElement | null>>([]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  const submit = async (code: string) => {
    setLoading(true);
    try {
      await verifyOtp(email, code);
      toast.success("Email verified! You can log in now.");
      router.replace("/login");
    } catch (err) {
      toast.error(getErrorMessage(err));
      setDigits(Array(LENGTH).fill(""));
      refs.current[0]?.focus();
    } finally {
      setLoading(false);
    }
  };

  const setAt = (i: number, value: string) => {
    const v = value.replace(/\D/g, "");
    if (!v) {
      setDigits((d) => d.map((x, idx) => (idx === i ? "" : x)));
      return;
    }
    // supports typing one digit or pasting the whole code
    const next = [...digits];
    v.slice(0, LENGTH - i).split("").forEach((ch, k) => (next[i + k] = ch));
    setDigits(next);
    refs.current[Math.min(i + v.length, LENGTH - 1)]?.focus();
    if (next.every(Boolean)) submit(next.join(""));
  };

  const onKeyDown = (i: number, e: React.KeyboardEvent) => {
    if (e.key === "Backspace" && !digits[i] && i > 0) refs.current[i - 1]?.focus();
  };

  const resend = async () => {
    try {
      await resendOtp(email);
      toast.success("A new code was sent.");
      setCooldown(30);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  return (
    <div className="glass-strong rounded-3xl p-6 sm:p-8">
      <h1 className="text-2xl font-bold text-white">Verify your email</h1>
      <p className="mt-1 text-sm text-slate-400">
        We sent a 6-digit code to <span className="font-medium text-white">{email || "your email"}</span>. It expires in 5 minutes.
      </p>

      <div className="mt-8 flex justify-between gap-2" role="group" aria-label="One-time code">
        {digits.map((d, i) => (
          <input
            key={i}
            ref={(el) => { refs.current[i] = el; }}
            value={d}
            onChange={(e) => setAt(i, e.target.value)}
            onKeyDown={(e) => onKeyDown(i, e)}
            inputMode="numeric"
            autoComplete={i === 0 ? "one-time-code" : "off"}
            aria-label={`Digit ${i + 1}`}
            autoFocus={i === 0}
            className="focus-ring h-14 w-12 rounded-xl border border-white/10 bg-white/[0.04] text-center text-xl font-semibold text-white transition-colors focus:border-brand-400 sm:w-14"
          />
        ))}
      </div>

      <Button size="lg" className="mt-8 w-full" loading={loading} disabled={digits.some((d) => !d)} onClick={() => submit(digits.join(""))}>
        Verify
      </Button>
      <p className="mt-5 text-center text-sm text-slate-400">
        Didn&apos;t get it?{" "}
        <button onClick={resend} disabled={cooldown > 0 || !email} className="font-medium text-brand-300 hover:underline disabled:cursor-not-allowed disabled:text-slate-600 disabled:no-underline">
          {cooldown > 0 ? `Resend in ${cooldown}s` : "Resend code"}
        </button>
      </p>
      <p className="mt-3 text-center text-xs text-slate-600">
        Developing locally? Open Mailpit at <span className="text-slate-400">localhost:8025</span> to read the code.
      </p>
      <p className="mt-4 text-center text-sm"><Link href="/login" className="text-slate-500 hover:text-white">Back to log in</Link></p>
    </div>
  );
}

export default function VerifyOtpPage() {
  return (
    <Suspense>
      <VerifyForm />
    </Suspense>
  );
}
