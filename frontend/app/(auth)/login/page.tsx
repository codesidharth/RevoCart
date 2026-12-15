"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import axios from "axios";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/hooks/useAuth";
import { getErrorMessage } from "@/lib/api";

const schema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(1, "Enter your password"),
});
type Values = z.infer<typeof schema>;

function LoginForm() {
  const router = useRouter();
  const next = useSearchParams().get("next") ?? "/";
  const login = useAuth((s) => s.login);
  const [loading, setLoading] = useState(false);
  const { register, handleSubmit, getValues, formState: { errors } } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = async (v: Values) => {
    setLoading(true);
    try {
      await login(v.email, v.password);
      toast.success("Welcome back!");
      router.replace(next);
    } catch (err) {
      // Backend answers 401 for both a wrong password and an unverified (inactive) account
      if (axios.isAxiosError(err) && err.response?.status === 401) {
        toast.error("Incorrect email or password, or your email isn't verified yet.", {
          action: { label: "Verify email", onClick: () => router.push(`/verify-otp?email=${encodeURIComponent(getValues("email"))}`) },
        });
      } else {
        toast.error(getErrorMessage(err));
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="glass-strong rounded-3xl p-6 sm:p-8">
      <h1 className="text-2xl font-bold text-white">Welcome back</h1>
      <p className="mt-1 text-sm text-slate-400">Log in to continue to RevoCart.</p>
      <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4" noValidate>
        <Input label="Email" type="email" autoComplete="email" placeholder="you@example.com" error={errors.email?.message} {...register("email")} />
        <Input label="Password" type="password" autoComplete="current-password" placeholder="••••••••" error={errors.password?.message} {...register("password")} />
        <Button type="submit" size="lg" className="w-full" loading={loading}>Log in</Button>
      </form>
      <p className="mt-6 text-center text-sm text-slate-400">
        New here? <Link href="/register" className="font-medium text-brand-300 hover:underline">Create an account</Link>
      </p>
    </div>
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
