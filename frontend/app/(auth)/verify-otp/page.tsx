"use client";

import { motion } from "framer-motion";
import { Check } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { AuthFrame, Reveal } from "@/components/auth/AuthFrame";
import { useScene } from "@/components/three/sceneStore";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/hooks/useAuth";
import { getErrorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";

const LENGTH = 6;
const COOLDOWN = 30;

function VerifyForm() {
  const router = useRouter();
  const params = useSearchParams();
  const [email, setEmail] = useState(params.get("email") ?? "");
  const { verifyOtp, resendOtp } = useAuth();
  const setMood = useScene((s) => s.setMood);

  const [digits, setDigits] = useState<string[]>(Array(LENGTH).fill(""));
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);
  const [shakeKey, setShakeKey] = useState(0);
  const [cooldown, setCooldown] = useState(COOLDOWN);
  const refs = useRef<Array<HTMLInputElement | null>>([]);

  useEffect(() => setMood("otp"), [setMood]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  const submit = async (code: string) => {
    if (!email || loading) return;
    setLoading(true);
    try {
      await verifyOtp(email, code);
      setMood("success");
      setDone(true);
      setTimeout(() => router.replace(`/login?verified=1&email=${encodeURIComponent(email)}`), 1500);
    } catch (err) {
      setMood("error");
      toast.error(getErrorMessage(err, "That code didn't work."));
      setDigits(Array(LENGTH).fill(""));
      setShakeKey((k) => k + 1);
      refs.current[0]?.focus();
      setTimeout(() => setMood("otp"), 1600);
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
    // handles typing one digit AND pasting the whole code
    const next = [...digits];
    v.slice(0, LENGTH - i).split("").forEach((ch, k) => (next[i + k] = ch));
    setDigits(next);
    refs.current[Math.min(i + v.length, LENGTH - 1)]?.focus();
    if (next.every(Boolean)) submit(next.join(""));
  };

  const onKeyDown = (i: number, e: React.KeyboardEvent) => {
    if (e.key === "Backspace" && !digits[i] && i > 0) refs.current[i - 1]?.focus();
    if (e.key === "ArrowLeft" && i > 0) refs.current[i - 1]?.focus();
    if (e.key === "ArrowRight" && i < LENGTH - 1) refs.current[i + 1]?.focus();
  };

  const resend = async () => {
    try {
      await resendOtp(email);
      toast.success("A new code is on its way.");
      setCooldown(COOLDOWN);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  if (done) {
    return (
      <AuthFrame step="02 / 03" stepName="Verified" title={<>You&apos;re <em>in.</em></>} subtitle="Email confirmed. Taking you to log in.">
        <motion.div initial={{ scale: 0.6, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={{ type: "spring", stiffness: 260, damping: 18 }} className="grid h-16 w-16 place-items-center rounded-full bg-volt text-volt-ink">
          <Check className="h-8 w-8" strokeWidth={3} />
        </motion.div>
      </AuthFrame>
    );
  }

  return (
    <AuthFrame
      step="02 / 03"
      stepName="Verify email"
      title={
        <>
          Check your <em>inbox.</em>
        </>
      }
      subtitle={
        email ? (
          <>
            We sent a 6-digit code to <span className="text-bone-50">{email}</span>. It expires in 5 minutes.
          </>
        ) : (
          "Enter your email, then the 6-digit code we send you."
        )
      }
    >
      {!email && (
        <Reveal className="mb-6">
          <Input label="Email" type="email" placeholder="you@example.com" onBlur={(e) => setEmail(e.target.value.trim())} />
        </Reveal>
      )}

      <Reveal>
        <div key={shakeKey} className={cn("flex justify-between gap-2", shakeKey > 0 && "animate-shake")} role="group" aria-label="One-time code">
          {digits.map((d, i) => (
            <input
              key={i}
              ref={(el) => {
                refs.current[i] = el;
              }}
              value={d}
              onChange={(e) => setAt(i, e.target.value)}
              onKeyDown={(e) => onKeyDown(i, e)}
              onFocus={(e) => e.target.select()}
              inputMode="numeric"
              autoComplete={i === 0 ? "one-time-code" : "off"}
              aria-label={`Digit ${i + 1} of ${LENGTH}`}
              autoFocus={i === 0 && !!email}
              className={cn(
                "focus-ring h-16 w-full min-w-0 rounded-[10px] border bg-ink-800 text-center font-mono text-2xl text-bone-50 transition-colors focus:border-volt focus-visible:ring-0 focus-visible:ring-offset-0",
                d ? "border-white/30" : "border-white/10",
              )}
            />
          ))}
        </div>
      </Reveal>

      <Reveal>
        <Button size="lg" className="mt-7 w-full" loading={loading} disabled={digits.some((d) => !d) || !email} onClick={() => submit(digits.join(""))}>
          Verify and continue
        </Button>
      </Reveal>

      <Reveal>
        <p className="mt-6 text-center text-sm text-bone-500">
          Didn&apos;t get it?{" "}
          <button onClick={resend} disabled={cooldown > 0 || !email} className="text-bone-50 underline decoration-white/30 underline-offset-4 hover:decoration-volt disabled:cursor-not-allowed disabled:text-bone-700 disabled:no-underline">
            {cooldown > 0 ? `Resend in ${cooldown}s` : "Resend code"}
          </button>
        </p>
        <p className="mt-2 text-center font-mono text-[11px] text-bone-700">DEV: codes arrive in Mailpit, localhost:8025</p>
        <p className="mt-5 text-center text-sm">
          <Link href="/login" className="text-bone-500 hover:text-bone-50">
            Back to log in
          </Link>
        </p>
      </Reveal>
    </AuthFrame>
  );
}

export default function VerifyOtpPage() {
  return (
    <Suspense>
      <VerifyForm />
    </Suspense>
  );
}
