import type { ReactNode } from "react";

import { AuthGuard } from "@/components/layout/AuthGuard";

// Everything under /admin requires a logged-in staff superuser (spec: is_staff AND is_superuser).
export default function AdminLayout({ children }: { children: ReactNode }) {
  return <AuthGuard adminOnly>{children}</AuthGuard>;
}
