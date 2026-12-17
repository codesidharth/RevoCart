"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { AuthFrame, Reveal } from "@/components/auth/AuthFrame";
import { useScene } from "@/components/three/sceneStore";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/hooks/useAuth";
import { getErrorMessage, getFieldErrors } from "@/lib/api";
import { passwordStrength } from "@/lib/password";
import { cn } from "@/lib/utils";

const schema = z
  .object({
    full_name: z.string().trim().min(2, "Enter your full name"),
    email: z.string().trim().email("Enter a valid email address"),
    phone: z.string().regex(/^[6-9]\d{9}$/, "Enter a 10-digit Indian mobile number"),
    password: z.string().min(8, "Use at least 8 characters"),
    confirm: z.string(),
  })
  .refine((v) => v.password === v.confirm, { path: ["confirm"], message: "Passwords don't match" });
type Values = z.infer<typeof schema>;

export default function RegisterPage() {
  const router = useRouter();
  const registerUser = useAuth((s) => s.register);
  const setMood = useScene((s) => s.setMood);
  const [loading, setLoading] = useState(false);
  const [emailTaken, setEmailTaken] = useState(false);

  const {
    register,
    handleSubmit,
    watch,
    setError,
    getValues,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema), mode: "onTouched" });

  useEffect(() => setMood("idle"), [setMood]);

  const strength = passwordStrength(watch("password") ?? "");

  const onSubmit = async ({ confirm: _confirm, ...values }: Values) => {
    setLoading(true);
    setEmailTaken(false);
    try {
      await registerUser(values);
      setMood("otp");
      toast.success("Account created. We emailed you a 6-digit code.");
      router.push(`/verify-otp?email=${encodeURIComponent(values.email)}`);
    } catch (err) {
      setMood("error");
      const fields = getFieldErrors(err);
      const names = Object.keys(fields);
      if (names.length) {
        names.forEach((name) => setError(name as keyof Values, { message: fields[name] }));
        if (fields.email) setEmailTaken(true);
      } else {
        toast.error(getErrorMessage(err));
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthFrame
      step="01 / 03"
      stepName="Create account"
      title={
        <>
          Start with the <em>basics.</em>
        </>
      }
      subtitle="Browse freely. We only verify your ID when you buy, sell or book a repair."
    >
      <form onSubmit={handleSubmit(onSubmit)} onFocusCapture={() => setMood("focus")} className="space-y-5" noValidate>
        <Reveal>
          <Input label="Full name" autoComplete="name" placeholder="As on your ID" error={errors.full_name?.message} {...register("full_name")} />
        </Reveal>
        <Reveal>
          <Input label="Email" type="email" autoComplete="email" placeholder="you@example.com" error={errors.email?.message} {...register("email")} />
          {emailTaken && (
            <p className="mt-2 text-[13px] text-bone-500">
              Registered earlier but never verified?{" "}
              <Link href={`/verify-otp?email=${encodeURIComponent(getValues("email"))}`} className="text-volt underline-offset-4 hover:underline">
                Verify this email
              </Link>
            </p>
          )}
        </Reveal>
        <Reveal>
          <Input label="Mobile number" type="tel" inputMode="numeric" autoComplete="tel-national" prefix="+91" maxLength={10} placeholder="98765 43210" error={errors.phone?.message} {...register("phone")} />
        </Reveal>
        <Reveal className="grid gap-5 sm:grid-cols-2">
          <div>
            <Input label="Password" type="password" autoComplete="new-password" error={errors.password?.message} {...register("password")} />
            <div className="mt-2.5" aria-live="polite">
              <div className="flex gap-1">
                {[1, 2, 3, 4].map((n) => (
                  <span key={n} className={cn("h-[3px] flex-1 rounded-full bg-white/10 transition-colors duration-300", strength.score >= n && (strength.score <= 1 ? "bg-signal-bad" : strength.score === 2 ? "bg-signal-warn" : "bg-volt"))} />
                ))}
              </div>
              <p className="label mt-1.5 h-4">{strength.label}</p>
            </div>
          </div>
          <Input label="Confirm" type="password" autoComplete="new-password" error={errors.confirm?.message} {...register("confirm")} />
        </Reveal>
        <Reveal>
          <Button type="submit" size="lg" className="w-full" loading={loading}>
            Create account
          </Button>
        </Reveal>
      </form>
      <p className="mt-7 text-center text-sm text-bone-500">
        Already registered?{" "}
        <Link href="/login" className="text-bone-50 underline decoration-white/30 underline-offset-4 hover:decoration-volt">
          Log in
        </Link>
      </p>
    </AuthFrame>
  );
}
