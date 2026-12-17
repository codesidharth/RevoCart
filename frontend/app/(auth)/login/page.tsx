"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import axios from "axios";
import { BadgeCheck, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { AuthFrame, Reveal } from "@/components/auth/AuthFrame";
import { useScene } from "@/components/three/sceneStore";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/hooks/useAuth";
import { getErrorMessage } from "@/lib/api";
import { safeNextPath } from "@/lib/utils";

const schema = z.object({
  email: z.string().trim().email("Enter a valid email address"),
  password: z.string().min(1, "Enter your password"),
});
type Values = z.infer<typeof schema>;

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNextPath(params.get("next"));
  const verified = params.get("verified") === "1";
  const login = useAuth((s) => s.login);
  const status = useAuth((s) => s.status);
  const setMood = useScene((s) => s.setMood);
  const [loading, setLoading] = useState(false);
  const [problem, setProblem] = useState<null | { text: string; verifyEmail?: boolean }>(null);

  const {
    register,
    handleSubmit,
    getValues,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema), mode: "onTouched", defaultValues: { email: params.get("email") ?? "" } });

  useEffect(() => setMood(verified ? "success" : "idle"), [setMood, verified]);

  // Already logged in (e.g. opened /login in a second tab): skip the form
  useEffect(() => {
    if (status === "authenticated" && !loading) router.replace(next);
  }, [status, loading, next, router]);

  const onSubmit = async (v: Values) => {
    setLoading(true);
    setProblem(null);
    try {
      await login(v.email, v.password);
      setMood("success");
      // brief pause so the device's unlock animation is seen
      setTimeout(() => router.replace(next), 900);
    } catch (err) {
      setMood("error");
      setLoading(false);
      if (axios.isAxiosError(err) && err.response?.status === 401) {
        // The backend answers 401 for a wrong password AND for an account whose email isn't verified yet.
        setProblem({ text: "That email and password don't match, or the email hasn't been verified yet.", verifyEmail: true });
      } else {
        setProblem({ text: getErrorMessage(err) });
      }
      setTimeout(() => setMood("idle"), 1800);
    }
  };

  return (
    <AuthFrame
      step="03 / 03"
      stepName="Log in"
      title={
        <>
          Welcome <em>back.</em>
        </>
      }
      subtitle="Log in to buy, sell and repair with RevoCart."
    >
      {verified && !problem && (
        <Reveal className="mb-6">
          <div className="flex items-start gap-3 rounded-[10px] border border-volt/30 bg-volt/[0.06] p-3.5 text-sm text-bone-100" role="status">
            <BadgeCheck className="mt-0.5 h-4 w-4 shrink-0 text-volt" />
            Email verified. Log in to continue.
          </div>
        </Reveal>
      )}
      {problem && (
        <div className="mb-6 flex items-start gap-3 rounded-[10px] border border-signal-bad/40 bg-signal-bad/[0.07] p-3.5 text-sm text-bone-100" role="alert">
          <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0 text-signal-bad" />
          <div>
            <p>{problem.text}</p>
            {problem.verifyEmail && (
              <Link href={`/verify-otp?email=${encodeURIComponent(getValues("email"))}`} className="mt-1.5 inline-block text-volt underline-offset-4 hover:underline">
                Verify my email →
              </Link>
            )}
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} onFocusCapture={() => !loading && setMood("focus")} className="space-y-5" noValidate>
        <Reveal>
          <Input label="Email" type="email" autoComplete="email" placeholder="you@example.com" error={errors.email?.message} {...register("email")} />
        </Reveal>
        <Reveal>
          <Input label="Password" type="password" autoComplete="current-password" placeholder="Your password" error={errors.password?.message} {...register("password")} />
        </Reveal>
        <Reveal>
          <Button type="submit" size="lg" className="w-full" loading={loading}>
            Log in
          </Button>
        </Reveal>
      </form>
      <p className="mt-7 text-center text-sm text-bone-500">
        New to RevoCart?{" "}
        <Link href="/register" className="text-bone-50 underline decoration-white/30 underline-offset-4 hover:decoration-volt">
          Create an account
        </Link>
      </p>
    </AuthFrame>
  );
}

export default function LoginPage() {
  // useSearchParams() must sit inside Suspense in the App Router
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
