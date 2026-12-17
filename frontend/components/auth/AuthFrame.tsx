"use client";

import { motion } from "framer-motion";
import type { ReactNode } from "react";

const container = { hidden: {}, show: { transition: { staggerChildren: 0.07, delayChildren: 0.05 } } };
const item = { hidden: { opacity: 0, y: 18 }, show: { opacity: 1, y: 0, transition: { duration: 0.5, ease: [0.22, 1, 0.36, 1] as const } } };

/** Staggered-reveal wrapper. Wrap each logical block of a form in <Reveal> for the entrance animation. */
export function Reveal({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <motion.div variants={item} className={className}>
      {children}
    </motion.div>
  );
}

/**
 * Shared frame for every auth screen: numbered step label, serif headline, then the form.
 *   <AuthFrame step="01 / 03" stepName="Create account" title={<>Make it <em>yours.</em></>} subtitle="...">
 */
export function AuthFrame({ step, stepName, title, subtitle, children }: { step: string; stepName: string; title: ReactNode; subtitle?: ReactNode; children: ReactNode }) {
  return (
    <motion.div variants={container} initial="hidden" animate="show" className="panel ticks rounded-2xl p-7 sm:p-9">
      <Reveal>
        <p className="label flex items-center gap-3">
          <span className="text-volt">{step}</span>
          <span className="h-px flex-1 bg-white/10" />
          <span>{stepName}</span>
        </p>
      </Reveal>
      <Reveal>
        <h1 className="headline mt-6 text-[44px] sm:text-[52px] [&_em]:text-volt">{title}</h1>
      </Reveal>
      {subtitle && (
        <Reveal>
          <p className="mt-3 max-w-sm text-[15px] leading-relaxed text-bone-500">{subtitle}</p>
        </Reveal>
      )}
      <div className="mt-8">{children}</div>
    </motion.div>
  );
}
