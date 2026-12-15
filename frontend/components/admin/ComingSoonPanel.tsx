import { Construction } from "lucide-react";

import { Card } from "@/components/ui/Card";

/** Placeholder for admin tabs whose backend endpoint belongs to a teammate. Replace when the endpoint lands. */
export function ComingSoonPanel({ title, owner, endpoints, note }: { title: string; owner: string; endpoints: string[]; note: string }) {
  return (
    <Card className="flex flex-col items-start gap-4 p-8 sm:flex-row">
      <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-brand-500/15 text-brand-300">
        <Construction className="h-6 w-6" />
      </span>
      <div>
        <h2 className="text-lg font-semibold text-white">{title}</h2>
        <p className="mt-1 text-sm text-slate-400">{note}</p>
        <p className="mt-4 text-xs uppercase tracking-wide text-slate-500">Waiting on {owner}</p>
        <ul className="mt-2 space-y-1">
          {endpoints.map((e) => (
            <li key={e}><code className="rounded-md bg-white/5 px-2 py-0.5 font-mono text-xs text-brand-300">{e}</code></li>
          ))}
        </ul>
      </div>
    </Card>
  );
}
