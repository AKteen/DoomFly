import { FileJson, FlaskConical, LoaderCircle, Play, Upload, Video as VideoIcon } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { FileDropzone } from "@/components/ui/file-dropzone";
import { Textarea } from "@/components/ui/textarea";
import presets from "@/data/presets.json";
import { api, type Job, type Simulation } from "@/lib/api";
import { cn } from "@/lib/utils";

const VIDEO_ACCEPT = ".mp4,.mov,.m4v,.avi,.mkv,.webm";

export function NewAnalysis({ busy, offline, onStarted }: { busy: boolean; offline: boolean; onStarted: (job: Job) => void }) {
  const [tab, setTab] = useState<"upload" | "simulate">("upload");
  const [video, setVideo] = useState<File | null>(null);
  const [telemetry, setTelemetry] = useState<File | null>(null);
  const [resetKey, setResetKey] = useState(0);
  const [sampleId, setSampleId] = useState<string | null>(null);
  const [telemetryKey, setTelemetryKey] = useState(0);
  const [presetId, setPresetId] = useState(presets[0].id);
  const [simText, setSimText] = useState(() => toText(presets[0]));
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const preset = presets.find((p) => p.id === presetId);

  async function start(run: () => Promise<Job>) {
    setSending(true);
    setError(null);
    try {
      const job = await run();
      onStarted(job);
      return true;
    } catch (err) {
      setError((err as Error).message);
      return false;
    } finally {
      setSending(false);
    }
  }

  async function submitUpload() {
    if (!video || !telemetry) return;
    if (await start(() => api.upload(video, telemetry))) {
      setVideo(null);
      setTelemetry(null);
      setSampleId(null);
      setResetKey((k) => k + 1);
    }
  }

  function submitSimulation() {
    let sim: Simulation;
    try {
      sim = JSON.parse(simText);
    } catch {
      setError("The simulation is not valid JSON.");
      return;
    }
    start(() => api.simulate(sim));
  }

  function useSampleTelemetry(id: string) {
    const p = presets.find((x) => x.id === id);
    if (!p) return;
    setTelemetry(new File([JSON.stringify(p.telemetry, null, 2)], `${p.id}.json`, { type: "application/json" }));
    setSampleId(id);
    setTelemetryKey((k) => k + 1);
  }

  const disabled = busy || sending || offline;

  return (
    <div>
      <div role="tablist" aria-label="Analysis type" className="m-3 grid grid-cols-2 gap-1 rounded-[3px] bg-sunken p-1">
        {(
          [
            ["upload", "Upload", Upload],
            ["simulate", "Simulate", FlaskConical],
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            role="tab"
            aria-selected={tab === id}
            onClick={() => {
              setTab(id);
              setError(null);
            }}
            className={cn(
              "flex h-8 items-center justify-center gap-1.5 rounded-[3px] text-xs font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-accent",
              tab === id ? "bg-accent text-on-accent" : "text-fg-muted hover:bg-raised/70 hover:text-fg",
            )}
          >
            <Icon className="size-3.5" aria-hidden />
            {label}
          </button>
        ))}
      </div>

      <div className="space-y-3 px-3 pb-3">
        <div hidden={tab !== "upload"} className="space-y-3">
          <FileDropzone
            key={`v${resetKey}`}
            multiple={false}
            accept={VIDEO_ACCEPT}
            maxSize={50 * 1024 * 1024}
            label="Video clip"
            hint="up to 60 s, 50 MB"
            icon={<VideoIcon className="size-4" />}
            onFiles={([f]) => setVideo(f)}
            onRemove={(f) => setVideo((cur) => (cur === f ? null : cur))}
          />
          <FileDropzone
            key={`t${resetKey}-${telemetryKey}`}
            multiple={false}
            accept=".json"
            maxSize={1_000_000}
            label="Telemetry JSON"
            hint="start_time and GPS points"
            icon={<FileJson className="size-4" />}
            onFiles={([f]) => {
              setTelemetry(f);
              setSampleId(null);
            }}
            onRemove={(f) => setTelemetry((cur) => (cur === f ? null : cur))}
          />
          <label className="block text-xs text-fg-muted">
            Or use sample telemetry
            <select
              value={sampleId ?? ""}
              onChange={(e) => {
                if (e.target.value) useSampleTelemetry(e.target.value);
                else {
                  setSampleId(null);
                  setTelemetry(null);
                }
              }}
              className="mt-1 h-8 w-full rounded-[3px] border border-border bg-sunken px-2 text-xs text-fg outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <option value="">Choose a sample</option>
              {presets.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label} ({p.telemetry.start_time.slice(11, 16)})
                </option>
              ))}
            </select>
          </label>
          <Button className="w-full" disabled={disabled || !video || !telemetry} onClick={submitUpload}>
            {sending ? <LoaderCircle className="animate-spin" /> : <Play />}
            {sending ? "Uploading" : "Analyse clip"}
          </Button>
        </div>

        <div hidden={tab !== "simulate"} className="space-y-3">
          <label className="block text-xs text-fg-muted">
            Scenario
            <select
              value={presetId}
              onChange={(e) => {
                const p = presets.find((x) => x.id === e.target.value)!;
                setPresetId(p.id);
                setSimText(toText(p));
              }}
              className="mt-1 h-8 w-full rounded-[3px] border border-border bg-sunken px-2 text-xs text-fg outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {presets.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label}
                </option>
              ))}
            </select>
          </label>
          {preset && <p className="text-xs text-fg-subtle">Expected: {preset.expect}</p>}
          <Textarea
            aria-label="Simulation JSON"
            value={simText}
            onChange={(e) => setSimText(e.target.value)}
            spellCheck={false}
            className="h-48 resize-y font-mono text-2xs leading-relaxed"
          />
          <Button className="w-full" disabled={disabled} onClick={submitSimulation}>
            {sending ? <LoaderCircle className="animate-spin" /> : <FlaskConical />}
            Run simulation
          </Button>
        </div>

        {busy && !sending && <p className="text-xs text-fg-muted">One analysis runs at a time. Wait for the current one to finish.</p>}
        {error && (
          <p role="alert" className="rounded-[3px] bg-danger px-3 py-2 text-xs font-medium text-on-danger">
            {error}
          </p>
        )}
      </div>
    </div>
  );
}

function toText({ name, telemetry, frames }: Simulation) {
  return JSON.stringify({ name, telemetry, frames }, null, 2);
}
