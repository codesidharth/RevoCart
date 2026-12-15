"use client";

import { Download, FileSpreadsheet } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { api, getErrorMessage } from "@/lib/api";
import type { ReportExport } from "@/lib/types";

const TYPES: Array<{ id: ReportExport["report_type"]; label: string; hint: string }> = [
  { id: "USERS", label: "Users", hint: "All registered accounts" },
  { id: "KYC", label: "KYC submissions", hint: "Masked IDs and review status" },
  { id: "AUDIT", label: "Audit log", hint: "Every staff action" },
];

/** Asks the backend (Celery) to build a CSV, then polls until it's ready to download. */
export function ReportsPanel() {
  const [jobs, setJobs] = useState<ReportExport[]>([]);
  const [starting, setStarting] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const pending = jobs.some((j) => j.status === "QUEUED");

  useEffect(() => {
    if (!pending) return;
    timer.current = setInterval(async () => {
      const updated = await Promise.all(
        jobs.map(async (j) => {
          if (j.status !== "QUEUED") return j;
          try {
            return (await api.get<ReportExport>(`/api/admin/reports/${j.id}/`)).data;
          } catch {
            return j;
          }
        }),
      );
      setJobs(updated);
    }, 2000);
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, [pending, jobs]);

  const start = async (type: ReportExport["report_type"]) => {
    setStarting(type);
    try {
      const { data } = await api.post<ReportExport>("/api/admin/reports/export/", { report_type: type });
      setJobs((j) => [data, ...j]);
      toast.success("Report queued");
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setStarting(null);
    }
  };

  return (
    <Card>
      <div className="flex items-center gap-2">
        <FileSpreadsheet className="h-5 w-5 text-brand-300" />
        <h2 className="text-lg font-semibold text-white">CSV exports</h2>
      </div>
      <p className="mt-1 text-sm text-slate-400">Reports are generated in the background. Sales and commission reports arrive with the orders module.</p>
      <div className="mt-5 grid gap-3 sm:grid-cols-3">
        {TYPES.map((t) => (
          <div key={t.id} className="rounded-xl border border-white/10 bg-white/[0.03] p-4">
            <p className="font-medium text-white">{t.label}</p>
            <p className="text-xs text-slate-500">{t.hint}</p>
            <Button size="sm" variant="secondary" className="mt-3 w-full" loading={starting === t.id} onClick={() => start(t.id)}>Generate CSV</Button>
          </div>
        ))}
      </div>
      {jobs.length > 0 && (
        <ul className="mt-5 divide-y divide-white/5">
          {jobs.map((j) => (
            <li key={j.id} className="flex items-center justify-between py-3">
              <div className="flex items-center gap-3">
                <span className="text-sm font-medium text-white">{j.report_type}</span>
                <Badge tone={j.status === "DONE" ? "success" : j.status === "FAILED" ? "danger" : "warning"}>{j.status === "QUEUED" ? "Generating..." : j.status}</Badge>
              </div>
              {j.status === "DONE" && j.download_url && (
                <a href={j.download_url} className="focus-ring inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm text-brand-300 hover:bg-white/5">
                  <Download className="h-4 w-4" /> Download
                </a>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
