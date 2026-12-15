/**
 * PLACEHOLDER home page - this file belongs to SANGAMESH (F2: frontend/app/page.tsx).
 * Sangamesh: replace everything here with the 9-section home feed.
 * It exists only so the app builds and Sidharth can demo the shell + 3D scene.
 */
import Link from "next/link";

import { Scene3D } from "@/components/three/Scene3D";
import { Button } from "@/components/ui/Button";

export default function HomePlaceholder() {
  return (
    <section className="relative isolate overflow-hidden">
      <Scene3D variant="hero" className="absolute inset-0 -z-10 opacity-80" />
      <div className="container-page flex min-h-[80vh] flex-col items-start justify-center gap-6 py-20">
        <span className="glass rounded-full px-4 py-1.5 text-xs font-medium text-brand-300">Certified refurbished - 32-point checked</span>
        <h1 className="max-w-2xl text-5xl font-bold leading-[1.05] tracking-tight text-white sm:text-6xl">
          Give great tech <span className="text-gradient">a second life.</span>
        </h1>
        <p className="max-w-xl text-lg text-slate-400">Buy, sell and repair electronics with verified stores near you.</p>
        <div className="flex gap-3">
          <Link href="/buy"><Button size="lg">Start shopping</Button></Link>
          <Link href="/price"><Button size="lg" variant="secondary">Get a trade-in price</Button></Link>
        </div>
      </div>
    </section>
  );
}
