"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Skeleton } from "@/components/ui/Card";
import { useAuth } from "@/hooks/useAuth";

/**
 * Wrap a page's content to require login (and optionally superuser):
 *   <AuthGuard adminOnly> ... </AuthGuard>
 * NOTE: this only hides the UI. The real protection is on the backend (every API checks permissions).
 */
export function AuthGuard({ children, adminOnly = false }: { children: ReactNode; adminOnly?: boolean }) {
  const { user, status } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "anonymous") router.replace("/login");
    if (status === "authenticated" && adminOnly && !(user?.is_staff && user.is_superuser)) router.replace("/");
  }, [status, user, adminOnly, router]);

  if (status === "loading" || status === "anonymous" || (adminOnly && !(user?.is_staff && user?.is_superuser))) {
    return (
      <div className="container-page space-y-4 py-10">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  return <>{children}</>;
}
