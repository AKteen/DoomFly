import { CircleX, FileText, LoaderCircle, Moon, RefreshCw, Sun, TriangleAlert, WifiOff } from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { AlertList } from "@/components/AlertList";
import { ChatPanel } from "@/components/ChatPanel";
import { FrameDialog, FrameGrid } from "@/components/FrameGrid";
import { BuzzMark, LogoMark, Wordmark } from "@/components/Logo";
import { NewAnalysis } from "@/components/NewAnalysis";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CardHeader } from "@/components/ui/card";
import { isRunning, VideoList } from "@/components/VideoList";
import { api, ApiError, type Alert, type Frame, type Health, type Job, type Video } from "@/lib/api";
import { applyTheme, readTheme, type Theme } from "@/lib/theme";
import { clock } from "@/lib/utils";

type Connection = "connecting" | "waking" | "online" | "offline";

const BUZZ_SEEN = "doomfly-buzz-seen";

function readBuzzSeen() {
  try {
    return localStorage.getItem(BUZZ_SEEN) === "1";
  } catch {
    return false;
  }
}

export default function App() {
  const [connection, setConnection] = useState<Connection>("connecting");
  const [health, setHealth] = useState<Health | null>(null);
  const [videos, setVideos] = useState<Video[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [frames, setFrames] = useState<Frame[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [openFrame, setOpenFrame] = useState<Frame | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [buzzOpen, setBuzzOpen] = useState(false);
  const [buzzHint, setBuzzHint] = useState(() => !readBuzzSeen());
  const [theme, setTheme] = useState<Theme>(() => readTheme());

  function rememberBuzz() {
    setBuzzHint(false);
    try {
      localStorage.setItem(BUZZ_SEEN, "1");
    } catch {
      /* private mode can block storage */
    }
  }

  function toggleBuzz() {
    if (!buzzOpen) rememberBuzz();
    setBuzzOpen((open) => !open);
  }

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    applyTheme(next);
    setTheme(next);
  }

  const selected = videos.find((v) => v.id === selectedId) ?? null;
  const running = videos.find(isRunning);

  useEffect(() => {
    let cancelled = false;
    let retry: ReturnType<typeof setTimeout>;
    const slow = setTimeout(() => !cancelled && setConnection((c) => (c === "connecting" ? "waking" : c)), 4000);
    setConnection("connecting");

    async function connect(tries: number) {
      try {
        const h = await api.health();
        if (cancelled) return;
        setHealth(h);
        setConnection("online");
        try {
          const list = await api.videos();
          if (cancelled) return;
          setVideos(list);
          setLoadError(null);
          setSelectedId((cur) => cur ?? list[0]?.id ?? null);
        } catch (err) {
          if (!cancelled) setLoadError((err as Error).message);
        }
      } catch {
        if (cancelled) return;
        if (tries < 6) {
          setConnection("waking");
          retry = setTimeout(() => connect(tries + 1), 5000);
        } else {
          setConnection("offline");
        }
      }
    }
    connect(0);
    return () => {
      cancelled = true;
      clearTimeout(slow);
      clearTimeout(retry);
    };
  }, [attempt]);

  useEffect(() => {
    setFrames([]);
    setAlerts([]);
    setOpenFrame(null);
    if (!selectedId) return;
    let cancelled = false;
    Promise.all([api.frames(selectedId), api.alerts(selectedId)])
      .then(([f, a]) => {
        if (cancelled) return;
        // A poll may already have delivered newer events.
        setFrames((cur) => (cur.length > f.length ? cur : f));
        setAlerts((cur) => (cur.length > a.length ? cur : a));
      })
      .catch((err: ApiError) => !cancelled && setLoadError(err.message));
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  // Poll the running job, loading its events alongside so the view stays in sync.
  const runningId = running?.id;
  useEffect(() => {
    if (!runningId) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const next = await api.video(runningId!);
        if (runningId === selectedId) {
          const [f, a] = await Promise.all([api.frames(runningId), api.alerts(runningId)]);
          if (cancelled) return;
          setFrames(f);
          setAlerts(a);
        }
        if (cancelled) return;
        setVideos((list) => list.map((v) => (v.id === next.id ? next : v)));
      } catch {
        /* keep polling through brief network errors */
      }
      if (!cancelled) timer = setTimeout(poll, 2000);
    }
    timer = setTimeout(poll, 1500);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [runningId, selectedId]);

  const onStarted = useCallback(async (job: Job) => {
    try {
      const created = await api.video(job.video_id);
      setVideos((list) => [created, ...list.filter((v) => v.id !== created.id)]);
      setSelectedId(created.id);
      setLoadError(null);
    } catch (err) {
      setLoadError((err as Error).message);
    }
  }, []);

  const openById = useCallback((id: number) => setOpenFrame(frames.find((f) => f.id === id) ?? null), [frames]);
  const alertFrameIds = useMemo(() => new Set(alerts.map((a) => a.frame_id)), [alerts]);

  const missing = health ? Object.entries(health.configured).filter(([, ok]) => !ok).map(([k]) => k) : [];

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-border/80 bg-bg/90 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-[1600px] items-center justify-between px-4">
          <div className="flex items-center gap-3">
            <h1 className="flex items-center gap-2.5">
              <LogoMark className="w-9" />
              <Wordmark className="text-xs sm:text-sm" />
            </h1>
            <p className="hidden border-l border-border pl-3 text-xs text-fg-subtle md:block">Drone security analyst</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              className="grid size-8 place-items-center rounded-[3px] border border-border bg-transparent text-fg-muted outline-none hover:bg-raised hover:text-fg focus-visible:ring-2 focus-visible:ring-accent"
            >
              {theme === "dark" ? <Sun className="size-4" aria-hidden /> : <Moon className="size-4" aria-hidden />}
            </button>
            <ConnectionBadge state={connection} />
          </div>
        </div>
      </header>

      <main className={`mx-auto max-w-[1600px] ${selected ? (buzzHint && !buzzOpen ? "pr-14 md:pr-44" : "pr-14") : ""}`}>
        <div className="space-y-4 px-4 pt-4 empty:hidden">
        {connection === "waking" && (
          <Banner icon={LoaderCircle} spin>
            Waking up the server. This can take up to a minute on the free hosting tier.
          </Banner>
        )}
        {connection === "offline" && (
          <Banner icon={WifiOff} danger action={<Button size="sm" variant="outline" onClick={() => setAttempt((n) => n + 1)}><RefreshCw /> Retry</Button>}>
            The server is unreachable. Check that the backend is running and try again.
          </Banner>
        )}
        {missing.length > 0 && (
          <Banner icon={TriangleAlert}>Server setup is incomplete. Missing configuration: {missing.join(", ")}.</Banner>
        )}
        {loadError && (
          <Banner icon={CircleX} danger action={<Button size="sm" variant="outline" onClick={() => setAttempt((n) => n + 1)}><RefreshCw /> Retry</Button>}>
            {loadError}
          </Banner>
        )}
        </div>

        <div className="grid items-stretch lg:grid-cols-[300px_minmax(0,1fr)]">
          <aside className="space-y-4 border-b border-border/80 bg-surface p-4 lg:min-h-[calc(100vh-3.5rem)] lg:border-r lg:border-b-0">
            <NewAnalysis busy={Boolean(running)} offline={connection !== "online"} onStarted={onStarted} />
            <VideoList videos={videos} selectedId={selectedId} onSelect={setSelectedId} />
          </aside>

          {selected ? (
            <>
              <div className="flex min-w-0 flex-col gap-8 p-6">
                <Overview video={selected} frames={frames} />
                <AlertList alerts={alerts} running={isRunning(selected)} onOpenFrame={openById} />
                <FrameGrid key={selected.id} videoId={selected.id} frames={frames} alertFrameIds={alertFrameIds} onOpen={setOpenFrame} />
              </div>
            </>
          ) : (
            <div className="grid min-h-80 place-items-center p-8 text-center">
              <div className="max-w-sm space-y-2">
                <div className="mb-6 flex flex-col items-center gap-3">
                  <LogoMark className="w-40" />
                  <Wordmark className="text-lg" />
                </div>
                <h2 className="text-lg font-bold">Know what happened at your gate</h2>
                <p className="text-sm text-fg-muted">
                  Upload a drone clip with its telemetry, or try one of the simulations, to get events, alerts and answers.
                </p>
              </div>
            </div>
          )}
        </div>
      </main>

      {selected && (
        <>
          {!buzzOpen && (
            <div className="fixed top-1/2 right-0 z-50 flex -translate-y-1/2 items-center">
              {buzzHint && (
                <button
                  type="button"
                  onClick={toggleBuzz}
                  aria-controls="buzz-drawer"
                  className="hidden rounded-l-[3px] border border-r-0 border-border bg-raised px-3 py-2 text-left outline-none hover:bg-sunken focus-visible:ring-2 focus-visible:ring-accent md:block"
                >
                  <span className="block text-xs font-semibold text-fg">Ask BUZZ</span>
                  <span className="mt-0.5 block text-2xs text-fg-muted">Questions about this clip</span>
                </button>
              )}
              <button
                type="button"
                onClick={toggleBuzz}
                aria-expanded={false}
                aria-controls="buzz-drawer"
                aria-label="Open BUZZ, questions about this clip"
                className="relative flex flex-col items-center gap-2 rounded-l-[3px] border border-r-0 border-l-accent bg-surface px-2 py-3 text-xs font-semibold tracking-[0.08em] outline-none hover:text-accent focus-visible:ring-2 focus-visible:ring-accent"
              >
                <span className="absolute top-1.5 left-1.5 size-2 rounded-[3px] bg-accent" aria-hidden>
                  {buzzHint && <span className="buzz-ping absolute inset-0 rounded-[3px] bg-accent" />}
                </span>
                <BuzzMark className="w-9" />
                <span className="[writing-mode:vertical-rl]">BUZZ</span>
              </button>
            </div>
          )}
          <aside
            id="buzz-drawer"
            aria-hidden={!buzzOpen}
            inert={!buzzOpen}
            className={`fixed top-14 right-0 z-40 h-[calc(100vh-3.5rem)] w-[min(380px,100vw)] border-l border-border/80 bg-surface transition-transform duration-200 ${buzzOpen ? "translate-x-0" : "translate-x-full"}`}
          >
            <ChatPanel
              key={selected.id}
              videoId={selected.id}
              ready={selected.status === "done"}
              onOpenFrame={openById}
              onClose={() => setBuzzOpen(false)}
            />
          </aside>
        </>
      )}

      <FrameDialog frame={openFrame} onClose={() => setOpenFrame(null)} />
    </div>
  );
}

function ConnectionBadge({ state }: { state: Connection }) {
  if (state === "online") return <Badge tone="success">Connected</Badge>;
  if (state === "offline") return <Badge tone="danger">Offline</Badge>;
  return (
    <Badge tone="warning">
      <LoaderCircle className="animate-spin" aria-hidden /> {state === "waking" ? "Waking server" : "Connecting"}
    </Badge>
  );
}

function Banner({
  icon: Icon,
  children,
  danger,
  spin,
  action,
}: {
  icon: typeof WifiOff;
  children: ReactNode;
  danger?: boolean;
  spin?: boolean;
  action?: ReactNode;
}) {
  return (
    <div
      role="status"
      className={`flex items-center gap-3 rounded-[3px] px-4 py-2.5 text-sm font-medium ${danger ? "bg-danger text-on-danger" : "bg-warning text-on-warning"}`}
    >
      <Icon className={`size-4 shrink-0 ${spin ? "animate-spin" : ""}`} aria-hidden />
      <span className="flex-1">{children}</span>
      {action}
    </div>
  );
}

function Overview({ video, frames }: { video: Video; frames: Frame[] }) {
  const running = isRunning(video);
  const pct = video.total ? Math.min(100, Math.round((video.done / video.total) * 100)) : 0;

  return (
    <>
      <CardHeader
        icon={FileText}
        iconClassName="text-fg"
        title={<span className="break-all">{video.name}</span>}
        action={
          frames.length > 0 && (
            <span className="shrink-0 text-xs text-fg-subtle tabular-nums">
              {frames[0].ts.slice(0, 10)} · {clock(frames[0].ts)} to {clock(frames[frames.length - 1].ts)}
            </span>
          )
        }
        className="flex-wrap px-0 pt-0 pb-4"
      />
      <div className="px-1 pb-2">
        {running ? (
          <div>
            <div className="mb-1.5 flex justify-between text-xs text-fg-muted">
              <span>{video.done >= video.total && video.total > 0 ? "Writing summary" : "Analysing frames"}</span>
              <span className="tabular-nums">
                {video.done}/{video.total}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-[3px] bg-sunken" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
              <div className="h-full bg-accent transition-[width] duration-500" style={{ width: `${pct}%` }} />
            </div>
          </div>
        ) : (
          <p className={`text-sm leading-relaxed ${video.status === "failed" ? "text-danger" : "text-fg"}`}>
            {video.summary ?? "No summary available."}
          </p>
        )}
      </div>
    </>
  );
}
