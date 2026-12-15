"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown, LogOut, Package, ShieldCheck, UserRound, Wallet } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { KycStatusBadge } from "@/components/kyc/KycStatusBadge";
import { useAuth } from "@/hooks/useAuth";
import { cn, initials } from "@/lib/utils";

/** Top-right avatar dropdown: Profile, Wallet, KYC status, Buyer/Seller toggle, Admin link, Logout. */
export function ProfileMenu() {
  const { user, logout, switchView, openKycModal } = useAuth();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onClick = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, []);

  if (!user) return null;
  const isAdmin = user.is_staff && user.is_superuser;

  const onSwitch = async (view: "BUYER" | "SELLER") => {
    if (view === user.active_view) return;
    try {
      await switchView(view);
      toast.success(`Switched to ${view === "BUYER" ? "Buyer" : "Seller"} view`);
    } catch (e) {
      toast.message((e as Error).message);
    }
  };

  const onLogout = async () => {
    await logout();
    setOpen(false);
    router.push("/");
    toast.success("Logged out");
  };

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="menu"
        aria-expanded={open}
        className="focus-ring glass flex items-center gap-2 rounded-xl py-1.5 pl-1.5 pr-3 transition-colors hover:bg-white/10"
      >
        <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-gradient text-xs font-bold text-white">
          {initials(user.full_name)}
        </span>
        <span className="hidden text-sm font-medium text-white sm:block">{user.full_name.split(" ")[0]}</span>
        <ChevronDown className={cn("h-4 w-4 text-slate-400 transition-transform", open && "rotate-180")} />
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            role="menu"
            initial={{ opacity: 0, y: -8, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.97 }}
            transition={{ duration: 0.15 }}
            className="glass-strong absolute right-0 mt-2 w-72 origin-top-right rounded-2xl p-2"
          >
            <div className="px-3 py-2">
              <p className="truncate text-sm font-semibold text-white">{user.full_name}</p>
              <p className="truncate text-xs text-slate-400">{user.email}</p>
              <div className="mt-2 flex items-center justify-between">
                <KycStatusBadge status={user.kyc_status} />
                {user.kyc_status !== "APPROVED" && user.kyc_status !== "PENDING" && (
                  <button onClick={() => { setOpen(false); openKycModal(); }} className="text-xs font-medium text-brand-300 hover:underline">
                    Verify now
                  </button>
                )}
              </div>
            </div>

            {/* Buyer / Seller toggle */}
            <div className="mx-2 my-2 grid grid-cols-2 rounded-xl bg-white/5 p-1" role="group" aria-label="Switch view">
              {(["BUYER", "SELLER"] as const).map((v) => (
                <button
                  key={v}
                  onClick={() => onSwitch(v)}
                  aria-pressed={user.active_view === v}
                  className={cn(
                    "rounded-lg py-1.5 text-xs font-semibold transition-all",
                    user.active_view === v ? "bg-brand-gradient text-white shadow-glow" : "text-slate-400 hover:text-white",
                  )}
                >
                  {v === "BUYER" ? "Buyer" : "Seller"}
                </button>
              ))}
            </div>

            <div className="my-1 h-px bg-white/10" />
            <MenuLink href="/profile" icon={UserRound} onClick={() => setOpen(false)}>My profile</MenuLink>
            <MenuLink href="/profile#wallet" icon={Wallet} onClick={() => setOpen(false)}>Wallet</MenuLink>
            <MenuLink href="/profile#orders" icon={Package} onClick={() => setOpen(false)}>Orders</MenuLink>
            {isAdmin && <MenuLink href="/admin" icon={ShieldCheck} onClick={() => setOpen(false)}>Admin portal</MenuLink>}
            <div className="my-1 h-px bg-white/10" />
            <button
              role="menuitem"
              onClick={onLogout}
              className="focus-ring flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-red-300 hover:bg-red-500/10"
            >
              <LogOut className="h-4 w-4" /> Log out
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function MenuLink({ href, icon: Icon, children, onClick }: { href: string; icon: typeof UserRound; children: React.ReactNode; onClick: () => void }) {
  return (
    <Link
      role="menuitem"
      href={href}
      onClick={onClick}
      className="focus-ring flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-slate-300 transition-colors hover:bg-white/5 hover:text-white"
    >
      <Icon className="h-4 w-4" /> {children}
    </Link>
  );
}
