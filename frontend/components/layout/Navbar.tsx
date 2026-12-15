"use client";

import { motion } from "framer-motion";
import { Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import { cn } from "@/lib/utils";

import { ProfileMenu } from "./ProfileMenu";

// Spec: exactly FIVE top-level routes. Do not add more.
export const NAV_ITEMS = [
  { href: "/", label: "Home" },
  { href: "/buy", label: "Buy" },
  { href: "/sell", label: "Sell" },
  { href: "/repair", label: "Repair" },
  { href: "/price", label: "Price" },
] as const;

export function Navbar() {
  const pathname = usePathname();
  const { user, status } = useAuth();
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => setOpen(false), [pathname]);

  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));

  return (
    <header
      className={cn(
        "fixed inset-x-0 top-0 z-50 transition-all duration-300",
        scrolled ? "py-2" : "py-4",
      )}
    >
      <div
        className={cn(
          "container-page flex h-14 items-center justify-between rounded-2xl transition-all duration-300",
          scrolled && "glass-strong max-w-6xl",
        )}
      >
        <Link href="/" className="focus-ring flex items-center gap-2 rounded-lg" aria-label="RevoCart home">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-brand-gradient text-lg font-black text-white shadow-glow">R</span>
          <span className="text-lg font-semibold tracking-tight text-white">
            Revo<span className="text-gradient">Cart</span>
          </span>
        </Link>

        <nav className="hidden items-center gap-1 md:flex" aria-label="Primary">
          {NAV_ITEMS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "focus-ring relative rounded-lg px-4 py-2 text-sm font-medium transition-colors",
                isActive(item.href) ? "text-white" : "text-slate-400 hover:text-white",
              )}
            >
              {isActive(item.href) && (
                <motion.span
                  layoutId="nav-pill"
                  className="absolute inset-0 -z-10 rounded-lg bg-white/10"
                  transition={{ type: "spring", stiffness: 380, damping: 30 }}
                />
              )}
              {item.label}
            </Link>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          {status === "authenticated" && user ? (
            <ProfileMenu />
          ) : status === "anonymous" ? (
            <div className="hidden items-center gap-2 sm:flex">
              <Link href="/login">
                <Button variant="ghost" size="sm">Log in</Button>
              </Link>
              <Link href="/register">
                <Button size="sm">Get started</Button>
              </Link>
            </div>
          ) : (
            <div className="h-9 w-24 animate-pulse rounded-xl bg-white/5" aria-hidden />
          )}
          <button
            className="focus-ring rounded-lg p-2 text-slate-300 hover:bg-white/10 md:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
          >
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {open && (
        <motion.nav
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass-strong container-page mx-4 mt-2 rounded-2xl p-3 md:hidden"
          aria-label="Mobile"
        >
          {NAV_ITEMS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={cn("block rounded-xl px-4 py-3 text-sm font-medium", isActive(item.href) ? "bg-white/10 text-white" : "text-slate-300")}
            >
              {item.label}
            </Link>
          ))}
          {status === "anonymous" && (
            <div className="mt-2 grid grid-cols-2 gap-2 border-t border-white/10 pt-3">
              <Link href="/login"><Button variant="secondary" className="w-full">Log in</Button></Link>
              <Link href="/register"><Button className="w-full">Sign up</Button></Link>
            </div>
          )}
        </motion.nav>
      )}
    </header>
  );
}
