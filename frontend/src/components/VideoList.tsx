import { CircleCheck, CircleX, History, LoaderCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { CardHeader } from "@/components/ui/card";
import type { Video } from "@/lib/api";
import { cn, listedAt } from "@/lib/utils";

export const isRunning = (v: Video | null | undefined) => v?.status === "queued" || v?.status === "processing";

export function VideoList({
  videos,
  selectedId,
  onSelect,
}: {
  videos: Video[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const [now, setNow] = useState(() => Date.now());
  const ordered = [...videos].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, []);

  return (
    <div>
      <CardHeader icon={History} title="Analyses" action={<span className="text-xs text-fg-subtle">{videos.length}</span>} />
      {videos.length === 0 ? (
        <p className="px-4 pb-4 text-xs text-fg-muted">Nothing analysed yet. Upload a clip or run a simulation.</p>
      ) : (
        <ul className="max-h-80 space-y-1 overflow-y-auto px-2 pb-3">
          {ordered.map((v) => (
            <li key={v.id}>
              <button
                onClick={() => onSelect(v.id)}
                aria-current={v.id === selectedId || undefined}
                className={cn(
                  "flex w-full items-center gap-3 rounded-[3px] border px-3 py-2.5 text-left transition-colors outline-none focus-visible:ring-2 focus-visible:ring-accent",
                  v.id === selectedId
                    ? "border-accent/35 bg-accent-soft"
                    : "border-transparent hover:bg-fg/5",
                )}
              >
                {isRunning(v) ? (
                  <LoaderCircle className="size-4 shrink-0 animate-spin text-accent" aria-label="Processing" />
                ) : v.status === "failed" ? (
                  <CircleX className="size-4 shrink-0 text-danger" aria-label="Failed" />
                ) : (
                  <CircleCheck className="size-4 shrink-0 text-success" aria-label="Done" />
                )}
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium text-fg">{v.name}</span>
                  <span className="block text-2xs text-fg-subtle">
                    <time dateTime={v.created_at} title={new Date(v.created_at).toLocaleString()}>
                      {listedAt(v.created_at, now)}
                    </time>
                    {" · "}
                    {isRunning(v) ? `${v.done}/${v.total}` : `${v.done} frames`}
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
