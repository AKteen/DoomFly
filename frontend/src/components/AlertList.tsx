import { Bell, Check, Lightbulb, MapPin } from "lucide-react";
import { RULES, SEVERITY } from "@/components/icons";
import { Badge } from "@/components/ui/badge";
import { CardHeader } from "@/components/ui/card";
import type { Alert } from "@/lib/api";
import { clock, cn, zoneLabel } from "@/lib/utils";

const ORDER = { high: 0, medium: 1, low: 2 };

export function AlertList({ alerts, running, onOpenFrame }: { alerts: Alert[]; running: boolean; onOpenFrame: (id: number) => void }) {
  const sorted = [...alerts].sort((a, b) => ORDER[a.severity] - ORDER[b.severity] || (a.sec ?? 0) - (b.sec ?? 0));
  return (
    <div className="border-t border-border/80 pt-2">
      <CardHeader icon={Bell} iconClassName="text-fg" title="Alerts" action={<span className="text-xs text-fg-subtle">{alerts.length}</span>} className="pt-5 pb-4" />
      {sorted.length === 0 ? (
        <div className="mb-2 flex items-center gap-2 rounded-[3px] bg-[oklch(0.3_0.05_151)] px-5 py-4 text-sm font-semibold text-[#b8ffb8]">
          <Check className="size-4" strokeWidth={2.5} aria-hidden />
          {running ? "No alerts so far." : "No alerts for this clip."}
        </div>
      ) : (
        <ul className={cn("grid gap-3 pb-2", sorted.length > 1 && "xl:grid-cols-2")}>
          {sorted.map((a) => {
            const sev = SEVERITY[a.severity] ?? SEVERITY.low;
            const rule = RULES[a.rule] ?? { label: a.rule, icon: Bell };
            return (
              <li key={a.id} className="rounded-[3px] border border-border/80 p-4">
                <div className="flex flex-wrap items-center gap-2.5">
                  <rule.icon className="size-4 text-fg" aria-hidden />
                  <span className="text-sm font-semibold">{rule.label}</span>
                  <Badge tone={sev.tone}>
                    <sev.icon aria-hidden />
                    {sev.label}
                  </Badge>
                  <button
                    onClick={() => onOpenFrame(a.frame_id)}
                    className="ml-auto rounded-[3px] text-xs font-medium text-accent tabular-nums hover:underline focus-visible:ring-2 focus-visible:ring-accent outline-none"
                  >
                    {clock(a.ts)}
                  </button>
                </div>
                <p className="mt-3 text-sm text-fg">{a.message}</p>
                <p className="mt-3 flex gap-1.5 text-xs text-fg-muted">
                  <Lightbulb className="mt-0.5 size-3.5 shrink-0 text-fg" aria-hidden />
                  {a.action}
                </p>
                <p className="mt-2 flex items-center gap-1.5 text-2xs text-fg-subtle">
                  <MapPin className="size-3 text-fg" aria-hidden />
                  {zoneLabel(a.zone)}
                </p>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
