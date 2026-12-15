"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Check, ExternalLink, FileText, Inbox, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, Skeleton } from "@/components/ui/Card";
import { api, getErrorMessage } from "@/lib/api";
import type { AdminKycItem } from "@/lib/types";
import { formatDate } from "@/lib/utils";

/** 1-click approval queue. Approve = one click; reject needs a helpful note so the customer can re-upload. */
export function KycQueuePanel() {
  const [items, setItems] = useState<AdminKycItem[] | null>(null);
  const [rejecting, setRejecting] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get<AdminKycItem[]>("/api/admin/kyc/queue/");
      setItems(data);
    } catch (err) {
      toast.error(getErrorMessage(err));
      setItems([]);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const decide = async (id: string, action: "approve" | "reject") => {
    setBusy(id);
    try {
      await api.post("/api/admin/kyc/queue/", { kyc_id: id, action, note: action === "reject" ? note : "" });
      setItems((prev) => prev?.filter((i) => i.id !== id) ?? null);
      setRejecting(null);
      setNote("");
      toast.success(action === "approve" ? "Approved" : "Rejected - customer can re-upload");
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  if (items === null) return <div className="space-y-3"><Skeleton className="h-28" /><Skeleton className="h-28" /></div>;

  if (items.length === 0)
    return (
      <Card className="flex flex-col items-center gap-2 py-14 text-center">
        <Inbox className="h-10 w-10 text-slate-600" />
        <p className="font-medium text-white">All caught up</p>
        <p className="text-sm text-slate-500">No KYC submissions waiting for review.</p>
        <Button variant="secondary" size="sm" className="mt-2" onClick={load}>Refresh</Button>
      </Card>
    );

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-400">{items.length} waiting for review</p>
        <Button variant="ghost" size="sm" onClick={load}>Refresh</Button>
      </div>
      <AnimatePresence initial={false}>
        {items.map((k) => (
          <motion.div key={k.id} layout exit={{ opacity: 0, x: 40 }} transition={{ duration: 0.2 }}>
            <Card>
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <p className="font-semibold text-white">{k.user_name}</p>
                  <p className="truncate text-sm text-slate-400">{k.user_email}</p>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <Badge tone="brand">{k.document_type.replace("_", " ")}</Badge>
                    <code className="font-mono text-xs text-slate-300">{k.document_number_masked}</code>
                    <span className="text-xs text-slate-500">{formatDate(k.created_at)}</span>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <a href={k.document_url} target="_blank" rel="noreferrer" className="focus-ring glass inline-flex h-9 items-center gap-1.5 rounded-xl px-3 text-sm text-slate-200 hover:bg-white/10">
                    <FileText className="h-4 w-4" /> View document <ExternalLink className="h-3 w-3 opacity-60" />
                  </a>
                  <Button size="sm" loading={busy === k.id} onClick={() => decide(k.id, "approve")}><Check className="h-4 w-4" /> Approve</Button>
                  <Button size="sm" variant="secondary" onClick={() => setRejecting(rejecting === k.id ? null : k.id)}><X className="h-4 w-4" /> Reject</Button>
                </div>
              </div>

              {rejecting === k.id && (
                <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} className="mt-4 overflow-hidden border-t border-white/10 pt-4">
                  <label htmlFor={`note-${k.id}`} className="text-sm font-medium text-slate-300">Reason shown to the customer</label>
                  <textarea
                    id={`note-${k.id}`}
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    rows={2}
                    placeholder="e.g. The photo is blurry - please upload a clearer image of the front side."
                    className="focus-ring mt-1.5 w-full rounded-xl border border-white/10 bg-white/[0.04] p-3 text-sm text-white placeholder:text-slate-500"
                  />
                  <div className="mt-2 flex justify-end">
                    <Button size="sm" variant="danger" disabled={!note.trim()} loading={busy === k.id} onClick={() => decide(k.id, "reject")}>Confirm rejection</Button>
                  </div>
                </motion.div>
              )}
            </Card>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}
