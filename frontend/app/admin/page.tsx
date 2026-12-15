"use client";

import { motion } from "framer-motion";
import { BookOpenCheck, FileBarChart, Hammer, ShieldCheck, Store, Wallet } from "lucide-react";
import { useState } from "react";

import { AuditLogPanel } from "@/components/admin/AuditLogPanel";
import { ComingSoonPanel } from "@/components/admin/ComingSoonPanel";
import { KycQueuePanel } from "@/components/admin/KycQueuePanel";
import { ReportsPanel } from "@/components/admin/ReportsPanel";
import { cn } from "@/lib/utils";

const TABS = [
  { id: "kyc", label: "KYC queue", icon: ShieldCheck },
  { id: "stores", label: "Store partners", icon: Store },
  { id: "catalog", label: "Catalog & grades", icon: BookOpenCheck },
  { id: "orders", label: "Orders & escrow", icon: Wallet },
  { id: "repairs", label: "Repairs", icon: Hammer },
  { id: "reports", label: "Reports & audit", icon: FileBarChart },
] as const;
type TabId = (typeof TABS)[number]["id"];

export default function AdminPage() {
  const [tab, setTab] = useState<TabId>("kyc");

  return (
    <div className="container-page py-8">
      <div className="mb-6">
        <h1 className="text-3xl font-bold text-white">Admin portal</h1>
        <p className="text-sm text-slate-400">Every action here is recorded in the audit log.</p>
      </div>

      <div className="glass mb-6 flex gap-1 overflow-x-auto rounded-2xl p-1.5" role="tablist" aria-label="Admin sections">
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => setTab(t.id)}
            className={cn(
              "focus-ring relative flex shrink-0 items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium transition-colors",
              tab === t.id ? "text-white" : "text-slate-400 hover:text-white",
            )}
          >
            {tab === t.id && <motion.span layoutId="admin-tab" className="absolute inset-0 rounded-xl bg-brand-gradient opacity-90 shadow-glow" transition={{ type: "spring", stiffness: 400, damping: 32 }} />}
            <t.icon className="relative h-4 w-4" />
            <span className="relative">{t.label}</span>
          </button>
        ))}
      </div>

      <motion.div key={tab} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2 }} role="tabpanel">
        {tab === "kyc" && <KycQueuePanel />}
        {tab === "reports" && (
          <div className="space-y-6">
            <ReportsPanel />
            <AuditLogPanel />
          </div>
        )}
        {tab === "stores" && (
          <ComingSoonPanel
            title="Store partner verification"
            owner="Sumit (M5)"
            endpoints={["POST /api/admin/stores/verify/"]}
            note="Review GSTIN details and the map pin for each store. UI is wired once the endpoint exists; the Leaflet StoreMap component comes from Sangamesh."
          />
        )}
        {tab === "catalog" && (
          <ComingSoonPanel
            title="Catalog, condition grades & 32-point checklist templates"
            owner="Bhavesh (M3)"
            endpoints={["/api/admin/catalog/"]}
            note="CRUD for categories, brands, products, grades and QC templates."
          />
        )}
        {tab === "orders" && (
          <ComingSoonPanel
            title="Orders, returns, disputes & escrow release"
            owner="Bhavesh (M3) + Varun (M2)"
            endpoints={["/api/admin/orders/returns/", "POST /api/admin/escrow/release/"]}
            note="Escrow release will call log_admin_action on the backend so it appears in the audit log."
          />
        )}
        {tab === "repairs" && (
          <ComingSoonPanel
            title="Repair ticket monitor"
            owner="Sumit (M4/M5)"
            endpoints={["/api/admin/repairs/"]}
            note="7-state repair lifecycle overview with oversight actions."
          />
        )}
      </motion.div>
    </div>
  );
}
