import { ArrowDownLeft, ArrowUpRight, Clock, List, MapPin, Minus, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { OBJECT_ICONS, OBJECT_TYPES } from "@/components/icons";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CardHeader } from "@/components/ui/card";
import { api, type DetectedObject, type Frame } from "@/lib/api";
import { clock, cn, zoneLabel } from "@/lib/utils";

const DIRECTION = {
  towards: { icon: ArrowDownLeft, label: "Towards camera" },
  away: { icon: ArrowUpRight, label: "Away from camera" },
  unclear: { icon: Minus, label: "Direction unclear" },
};

function ObjectChip({ obj }: { obj: DetectedObject }) {
  const Icon = OBJECT_ICONS[obj.type] ?? OBJECT_ICONS.other;
  const dir = DIRECTION[obj.direction] ?? DIRECTION.unclear;
  return (
    <Badge tone="accent" title={`${obj.action} · ${dir.label}`}>
      <Icon aria-hidden />
      {obj.color !== "unknown" ? `${obj.color} ` : ""}
      {obj.type}
      <dir.icon aria-label={dir.label} />
    </Badge>
  );
}

/** Combine a time-of-day with the clip's date, rolling over if the clip crosses midnight. */
function atTime(base: string, value: string) {
  if (!value) return undefined;
  const t = value.length === 5 ? `${value}:00` : value;
  const date = base.slice(0, 10);
  const candidate = `${date}T${t}`;
  const diff = new Date(base).getTime() - new Date(candidate).getTime();
  if (diff > 12 * 3600 * 1000) {
    const next = new Date(new Date(candidate).getTime() + 24 * 3600 * 1000);
    const pad = (n: number) => String(n).padStart(2, "0");
    return `${next.getFullYear()}-${pad(next.getMonth() + 1)}-${pad(next.getDate())}T${t}`;
  }
  return candidate;
}

export function FrameGrid({
  videoId,
  frames,
  alertFrameIds,
  onOpen,
}: {
  videoId: string;
  frames: Frame[];
  alertFrameIds: Set<number>;
  onOpen: (frame: Frame) => void;
}) {
  const [object, setObject] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [hideEmpty, setHideEmpty] = useState(false);
  const [filtered, setFiltered] = useState<Frame[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const base = frames[0]?.ts;
  const active = Boolean(object || from || to);

  useEffect(() => {
    if (!active || !base) {
      setFiltered(null);
      return;
    }
    const ctrl = new AbortController();
    api
      .frames(videoId, { object, from: atTime(base, from), to: atTime(base, to) }, ctrl.signal)
      .then((rows) => {
        setFiltered(rows);
        setError(null);
      })
      .catch((err: Error) => {
        if (err.name !== "AbortError") setError(err.message);
      });
    return () => ctrl.abort();
  }, [videoId, object, from, to, base, active, frames.length]);

  const source = active ? (filtered ?? []) : frames;
  const shown = [...(hideEmpty ? source.filter((f) => f.objects.length > 0) : source)].sort(
    (a, b) => b.sec - a.sec || b.id - a.id,
  );

  const clear = () => {
    setObject("");
    setFrom("");
    setTo("");
    setHideEmpty(false);
  };

  return (
    <div className="border-t border-border/80 pt-2">
      <CardHeader
        icon={List}
        iconClassName="text-fg"
        className="pt-5 pb-4"
        title="Events"
        action={
          <span className="text-xs text-fg-subtle tabular-nums">
            {shown.length} of {frames.length}
          </span>
        }
      />
      <div className="flex flex-wrap items-center gap-3 px-1 pb-5">
        <div className="flex flex-wrap gap-1" role="group" aria-label="Filter by object">
          {["", ...OBJECT_TYPES].map((type) => {
            const Icon = type ? OBJECT_ICONS[type as keyof typeof OBJECT_ICONS] : null;
            return (
              <button
                key={type || "all"}
                aria-pressed={object === type}
                onClick={() => setObject(type)}
                className={cn(
                  "flex h-8 items-center gap-1.5 rounded-[3px] border px-2.5 text-xs font-medium capitalize transition-colors outline-none focus-visible:ring-2 focus-visible:ring-accent",
                  object === type ? "border-accent bg-accent text-on-accent" : "border-border text-fg-muted hover:bg-raised hover:text-fg",
                )}
              >
                {Icon && <Icon className={cn("size-3.5", object === type ? "text-on-accent" : "text-fg")} aria-hidden />}
                {type || "All"}
              </button>
            );
          })}
        </div>
        <div className="flex items-center gap-1.5 text-xs text-fg-muted">
          <Clock className="size-3.5" aria-hidden />
          <input
            type="time"
            step={1}
            aria-label="From time"
            value={from}
            onChange={(e) => setFrom(e.target.value)}
            className="h-7 rounded-[3px] border border-border bg-sunken px-1.5 text-xs text-fg outline-none focus-visible:ring-2 focus-visible:ring-accent"
          />
          <span>to</span>
          <input
            type="time"
            step={1}
            aria-label="To time"
            value={to}
            onChange={(e) => setTo(e.target.value)}
            className="h-7 rounded-[3px] border border-border bg-sunken px-1.5 text-xs text-fg outline-none focus-visible:ring-2 focus-visible:ring-accent"
          />
        </div>
        <label className="flex items-center gap-1.5 text-xs text-fg-muted">
          <input type="checkbox" checked={hideEmpty} onChange={(e) => setHideEmpty(e.target.checked)} className="accent-accent" />
          Hide empty
        </label>
        {(active || hideEmpty) && (
          <Button variant="ghost" size="sm" className="h-7" onClick={clear}>
            <X /> Clear
          </Button>
        )}
      </div>

      {error && <p className="px-4 pb-3 text-xs text-danger">{error}</p>}

      {shown.length === 0 ? (
        <p className="px-1 pb-6 text-sm text-fg-muted">{frames.length ? "No events match these filters." : "No frames yet."}</p>
      ) : (
        <div className="max-h-[44rem] overflow-auto rounded-[3px] border border-border/80">
          <table className="w-full min-w-[720px] border-collapse text-left text-xs">
            <thead className="sticky top-0 bg-bg text-2xs font-medium tracking-wide text-fg-subtle uppercase">
              <tr className="border-b border-border/80">
                <th className="px-4 py-2.5 font-medium">Time</th>
                <th className="px-4 py-2.5 font-medium">Offset</th>
                <th className="px-4 py-2.5 font-medium">Zone</th>
                <th className="px-4 py-2.5 font-medium">Objects</th>
                <th className="px-4 py-2.5 font-medium">Event</th>
                <th className="px-4 py-2.5 text-right font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((f) => {
                const alert = alertFrameIds.has(f.id);
                return (
                  <tr
                    key={f.id}
                    className={cn("border-b border-border/70 last:border-b-0 hover:bg-raised/40", alert && "bg-danger/10")}
                  >
                    <td className="px-4 py-3 whitespace-nowrap">
                      <button
                        onClick={() => onOpen(f)}
                        className="font-mono font-medium text-fg tabular-nums outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent"
                      >
                        {clock(f.ts)}
                      </button>
                    </td>
                    <td className="px-4 py-3 font-mono text-fg-muted tabular-nums whitespace-nowrap">+{f.sec}s</td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className="inline-flex items-center gap-1.5 text-fg-muted">
                        <MapPin className="size-3 text-fg" aria-hidden />
                        {zoneLabel(f.zone)}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="flex flex-wrap gap-2">
                        {f.image_url && <img src={f.image_url} alt="" className="h-8 w-12 rounded-[3px] object-cover" />}
                        {f.objects.length ? f.objects.map((o, i) => <ObjectChip key={i} obj={o} />) : <span className="text-fg-subtle">None</span>}
                      </span>
                    </td>
                    <td className="max-w-md px-4 py-3">
                      <button onClick={() => onOpen(f)} className="text-left text-sm text-fg outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent">
                        {f.description}
                      </button>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {alert ? <Badge tone="danger">Alert</Badge> : <Badge tone="success">Logged</Badge>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function FrameDialog({ frame, onClose }: { frame: Frame | null; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (frame && !el.open) el.showModal();
    if (!frame && el.open) el.close();
  }, [frame]);

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      aria-label="Frame details"
      className="m-auto w-[min(720px,calc(100vw-2rem))] rounded-[3px] border border-border bg-surface p-0 text-fg backdrop:bg-black/70"
    >
      {frame && (
        <div>
          <div className="flex items-center justify-between px-4 py-3">
            <p className="text-sm font-semibold">
              Frame {frame.id} · <span className="tabular-nums">{clock(frame.ts)}</span> · {zoneLabel(frame.zone)}
            </p>
            <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close">
              <X />
            </Button>
          </div>
          {frame.image_url && <img src={frame.image_url} alt={frame.description} className="max-h-[60vh] w-full bg-black object-contain" />}
          <div className="space-y-3 p-4">
            <p className="text-sm">{frame.description}</p>
            {frame.objects.length > 0 ? (
              <table className="w-full text-left text-xs">
                <thead className="text-fg-subtle">
                  <tr className="border-b">
                    <th className="py-1.5 font-semibold">Object</th>
                    <th className="py-1.5 font-semibold">Colour</th>
                    <th className="py-1.5 font-semibold">Action</th>
                    <th className="py-1.5 font-semibold">Direction</th>
                  </tr>
                </thead>
                <tbody>
                  {frame.objects.map((o, i) => {
                    const Icon = OBJECT_ICONS[o.type] ?? OBJECT_ICONS.other;
                    return (
                      <tr key={i} className="border-b last:border-0">
                        <td className="py-2">
                          <span className="flex items-center gap-1.5 capitalize">
                            <Icon className="size-3.5 text-accent" aria-hidden />
                            {o.type}
                          </span>
                        </td>
                        <td className="py-2">{o.color}</td>
                        <td className="py-2">{o.action}</td>
                        <td className="py-2">{(DIRECTION[o.direction] ?? DIRECTION.unclear).label}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            ) : (
              <p className="text-xs text-fg-muted">No people or vehicles detected.</p>
            )}
          </div>
        </div>
      )}
    </dialog>
  );
}
