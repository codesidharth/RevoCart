"use client";

import { motion } from "framer-motion";
import { ArrowDownLeft, ArrowUpRight, Hourglass, Wallet } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { AuthGuard } from "@/components/layout/AuthGuard";
import { KycStatusBadge } from "@/components/kyc/KycStatusBadge";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, Skeleton } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/hooks/useAuth";
import { api, getErrorMessage } from "@/lib/api";
import type { WalletSummary } from "@/lib/types";
import { cn, formatDate, formatINR, initials } from "@/lib/utils";

export default function ProfilePage() {
  return (
    <AuthGuard>
      <ProfileContent />
    </AuthGuard>
  );
}

function ProfileContent() {
  const { user, openKycModal, switchView, refreshUser } = useAuth();
  const [name, setName] = useState(user?.full_name ?? "");
  const [phone, setPhone] = useState(user?.phone ?? "");
  const [saving, setSaving] = useState(false);

  if (!user) return null;
  const dirty = name !== user.full_name || phone !== user.phone;

  const save = async () => {
    setSaving(true);
    try {
      await api.patch("/api/users/profile/", { full_name: name, phone });
      await refreshUser();
      toast.success("Profile updated");
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="container-page space-y-8 py-8">
      {/* header */}
      <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="glass relative overflow-hidden rounded-3xl p-6 sm:p-8">
        <div className="absolute -right-20 -top-20 h-64 w-64 rounded-full bg-brand-500/20 blur-3xl" aria-hidden />
        <div className="relative flex flex-col items-start gap-5 sm:flex-row sm:items-center">
          <span className="grid h-20 w-20 place-items-center rounded-2xl bg-brand-gradient text-2xl font-bold text-white shadow-glow">{initials(user.full_name)}</span>
          <div className="flex-1">
            <h1 className="text-2xl font-bold text-white">{user.full_name}</h1>
            <p className="text-sm text-slate-400">{user.email} · {user.phone}</p>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <KycStatusBadge status={user.kyc_status} />
              <Badge tone="brand">{user.active_view === "BUYER" ? "Buyer view" : "Seller view"}</Badge>
              <span className="text-xs text-slate-500">Member since {new Date(user.date_joined).toLocaleDateString("en-IN", { month: "long", year: "numeric" })}</span>
            </div>
          </div>
          {user.kyc_status !== "APPROVED" && user.kyc_status !== "PENDING" && <Button onClick={openKycModal}>Verify identity</Button>}
        </div>
      </motion.div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* personal details */}
        <Card className="lg:col-span-2">
          <h2 className="text-lg font-semibold text-white">Personal details</h2>
          <div className="mt-5 grid gap-4 sm:grid-cols-2">
            <Input label="Full name" value={name} onChange={(e) => setName(e.target.value)} />
            <Input label="Mobile number" value={phone} onChange={(e) => setPhone(e.target.value)} />
            <Input label="Email" value={user.email} disabled hint="Email can't be changed." />
          </div>
          <div className="mt-5 flex justify-end">
            <Button onClick={save} loading={saving} disabled={!dirty}>Save changes</Button>
          </div>
        </Card>

        {/* buyer / seller */}
        <Card>
          <h2 className="text-lg font-semibold text-white">Account view</h2>
          <p className="mt-1 text-sm text-slate-400">One account, two views. Switch any time.</p>
          <div className="mt-5 space-y-2">
            {(["BUYER", "SELLER"] as const).map((v) => (
              <button
                key={v}
                onClick={() => switchView(v).then(() => toast.success(`Switched to ${v.toLowerCase()} view`)).catch((e: Error) => toast.message(e.message))}
                aria-pressed={user.active_view === v}
                className={cn(
                  "focus-ring flex w-full items-center justify-between rounded-xl border px-4 py-3 text-left text-sm transition-all",
                  user.active_view === v ? "border-brand-400 bg-brand-500/15 text-white shadow-glow" : "border-white/10 text-slate-400 hover:border-white/25",
                )}
              >
                <span className="font-medium">{v === "BUYER" ? "Buyer" : "Seller"}</span>
                {user.active_view === v && <Badge tone="brand">Active</Badge>}
              </button>
            ))}
          </div>
          {user.kyc_status !== "APPROVED" && <p className="mt-3 text-xs text-slate-500">Seller view unlocks after KYC approval.</p>}
        </Card>
      </div>

      <WalletSection />

      <section id="orders" className="scroll-mt-28">
        <Card>
          <h2 className="text-lg font-semibold text-white">Orders</h2>
          <p className="mt-2 text-sm text-slate-400">Your orders will appear here once the orders module (M3) is connected.</p>
        </Card>
      </section>
    </div>
  );
}

function WalletSection() {
  const [wallet, setWallet] = useState<WalletSummary | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "unavailable">("loading");

  useEffect(() => {
    // Varun's endpoint. The two spec docs disagree on the route name, so we try both.
    // TODO(Sidharth): keep only the agreed route once M2 is merged.
    (async () => {
      for (const url of ["/api/wallet/summary/", "/api/wallet/balance/"]) {
        try {
          const { data } = await api.get<WalletSummary>(url);
          setWallet(data);
          setState("ready");
          return;
        } catch (err) {
          const code = (err as { response?: { status?: number } }).response?.status;
          if (code === 403) break; // KYC gate: modal handled globally
        }
      }
      setState("unavailable");
    })();
  }, []);

  return (
    <section id="wallet" className="scroll-mt-28">
      <div className="mb-4 flex items-center gap-2">
        <Wallet className="h-5 w-5 text-brand-300" />
        <h2 className="text-lg font-semibold text-white">Wallet</h2>
      </div>
      {state === "loading" && <div className="grid gap-4 sm:grid-cols-2"><Skeleton className="h-28" /><Skeleton className="h-28" /></div>}
      {state === "unavailable" && (
        <Card><p className="text-sm text-slate-400">Wallet is available after KYC approval and once the wallet module (M2) is connected.</p></Card>
      )}
      {state === "ready" && wallet && (
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Card className="bg-gradient-to-br from-brand-600/20 to-transparent">
              <p className="text-sm text-slate-400">Cleared balance</p>
              <p className="mt-1 text-3xl font-bold text-white">{formatINR(wallet.cleared_balance)}</p>
            </Card>
            <Card>
              <p className="flex items-center gap-1.5 text-sm text-slate-400"><Hourglass className="h-4 w-4" /> Pending (escrow)</p>
              <p className="mt-1 text-3xl font-bold text-amber-300">{formatINR(wallet.pending_escrow)}</p>
            </Card>
          </div>
          <Card>
            <h3 className="mb-3 text-sm font-semibold text-slate-300">Recent activity</h3>
            <ul className="divide-y divide-white/5">
              {wallet.transactions.length === 0 && <li className="py-3 text-sm text-slate-500">No transactions yet.</li>}
              {wallet.transactions.map((t) => (
                <li key={t.id} className="flex items-center justify-between py-3">
                  <div className="flex items-center gap-3">
                    <span className="grid h-9 w-9 place-items-center rounded-xl bg-white/5">
                      {t.kind === "REDEEM" ? <ArrowUpRight className="h-4 w-4 text-red-300" /> : <ArrowDownLeft className="h-4 w-4 text-emerald-300" />}
                    </span>
                    <div>
                      <p className="text-sm font-medium text-white">{t.kind.replace("_", " ")}</p>
                      <p className="text-xs text-slate-500">{formatDate(t.created_at)}</p>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-semibold text-white">{formatINR(t.amount)}</p>
                    <Badge tone={t.status === "CLEARED" ? "success" : "warning"}>{t.status}</Badge>
                  </div>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      )}
    </section>
  );
}
