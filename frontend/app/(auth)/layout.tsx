import Link from "next/link";
import type { ReactNode } from "react";

import { Scene3D } from "@/components/three/Scene3D";

/** Split-screen auth layout: 3D showcase on the left (desktop), form on the right. */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <aside className="relative hidden overflow-hidden border-r border-white/10 lg:block">
        <Scene3D variant="auth" className="absolute inset-0" />
        <div className="absolute inset-0 bg-gradient-to-t from-ink-950 via-transparent to-ink-950/40" />
        <div className="relative flex h-full flex-col justify-between p-10">
          <Link href="/" className="flex w-fit items-center gap-2">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-brand-gradient text-lg font-black text-white shadow-glow">R</span>
            <span className="text-lg font-semibold text-white">Revo<span className="text-gradient">Cart</span></span>
          </Link>
          <div>
            <h2 className="max-w-md text-4xl font-bold leading-tight text-white">
              Tech that lasts, <span className="text-gradient">prices that make sense.</span>
            </h2>
            <p className="mt-3 max-w-sm text-slate-400">Certified refurbished devices, fair resale prices and trusted repair partners near you.</p>
          </div>
        </div>
      </aside>
      <section className="flex items-center justify-center px-4 py-12 sm:px-8">
        <div className="w-full max-w-md">{children}</div>
      </section>
    </div>
  );
}
