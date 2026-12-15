"use client";

import { ScrollText } from "lucide-react";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Card, Skeleton } from "@/components/ui/Card";
import { api } from "@/lib/api";
import type { AuditLogEntry } from "@/lib/types";
import { formatDate } from "@/lib/utils";

/** Read-only viewer for the append-only audit log (latest 200 entries). */
export function AuditLogPanel() {
  const [rows, setRows] = useState<AuditLogEntry[] | null>(null);

  useEffect(() => {
    api.get<AuditLogEntry[]>("/api/admin/reports/audit-logs/").then((r) => setRows(r.data)).catch(() => setRows([]));
  }, []);

  return (
    <Card>
      <div className="flex items-center gap-2">
        <ScrollText className="h-5 w-5 text-brand-300" />
        <h2 className="text-lg font-semibold text-white">Audit log</h2>
        <Badge>append-only</Badge>
      </div>
      <div className="mt-4 overflow-x-auto">
        {rows === null ? (
          <Skeleton className="h-32" />
        ) : rows.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-500">No admin actions recorded yet.</p>
        ) : (
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="pb-2 font-medium">When</th>
                <th className="pb-2 font-medium">Who</th>
                <th className="pb-2 font-medium">Action</th>
                <th className="pb-2 font-medium">Target</th>
                <th className="pb-2 font-medium">IP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {rows.map((r) => (
                <tr key={r.id} className="text-slate-300">
                  <td className="whitespace-nowrap py-2.5 pr-4 text-slate-400">{formatDate(r.created_at)}</td>
                  <td className="py-2.5 pr-4">{r.actor ?? "-"}</td>
                  <td className="py-2.5 pr-4"><Badge tone="brand">{r.action}</Badge></td>
                  <td className="py-2.5 pr-4 font-mono text-xs">{r.target_type}:{r.target_id.slice(0, 8)}</td>
                  <td className="py-2.5 font-mono text-xs text-slate-500">{r.ip_address ?? "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </Card>
  );
}
