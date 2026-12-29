export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");

export type VideoStatus = "queued" | "processing" | "done" | "failed";
export type ObjectType = "person" | "car" | "bike" | "truck" | "other";
export type Severity = "high" | "medium" | "low";

export interface Video {
  id: string;
  name: string;
  status: VideoStatus;
  done: number;
  total: number;
  summary: string | null;
  created_at: string;
}

export interface DetectedObject {
  type: ObjectType;
  color: string;
  action: string;
  direction: "towards" | "away" | "unclear";
}

export interface Frame {
  id: number;
  video_id: string;
  sec: number;
  ts: string;
  zone: string;
  image_url: string | null;
  description: string;
  objects: DetectedObject[];
}

export interface Alert {
  id: number;
  video_id: string;
  frame_id: number;
  rule: string;
  severity: Severity;
  message: string;
  action: string;
  ts: string | null;
  sec: number | null;
  zone: string | null;
  image_url: string | null;
}

export interface Citation {
  frame_id: number;
  ts: string;
  sec: number;
  zone: string;
  image_url: string | null;
}

export interface ChatReply {
  answer: string;
  citations: Citation[];
}

export interface Telemetry {
  start_time: string;
  points: { sec: number; lat: number; lon: number; alt?: number }[];
}

export interface Simulation {
  name: string;
  telemetry: Telemetry;
  frames: { sec: number; text: string }[];
}

export interface Health {
  status: string;
  busy: boolean;
  configured: { database: boolean; groq: boolean; cloudinary: boolean };
}

export interface Job {
  video_id: string;
  status: VideoStatus;
  total: number;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

function errorMessage(body: unknown, status: number) {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]) {
    const first = detail[0] as { loc?: unknown[]; msg?: string };
    return `${first.loc?.slice(1).join(".") ?? "Request"}: ${first.msg ?? "invalid"}`;
  }
  return `Request failed (${status}).`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, init);
  } catch (err) {
    if ((err as Error).name === "AbortError") throw err;
    throw new ApiError("Can't reach the server. It may be waking up.", 0);
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(errorMessage(body, res.status), res.status);
  return body as T;
}

const post = <T>(path: string, data: unknown) =>
  request<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });

export interface FrameFilters {
  object?: string;
  from?: string;
  to?: string;
}

export const api = {
  health: () => request<Health>("/health"),
  videos: () => request<Video[]>("/videos"),
  video: (id: string) => request<Video>(`/videos/${id}`),
  frames: (videoId: string, filters: FrameFilters = {}, signal?: AbortSignal) => {
    const params = new URLSearchParams({ video_id: videoId });
    for (const [k, v] of Object.entries(filters)) if (v) params.set(k, v);
    return request<Frame[]>(`/frames?${params}`, { signal });
  },
  alerts: (videoId: string) => request<Alert[]>(`/alerts?video_id=${videoId}`),
  upload: (video: File, telemetry: File) => {
    const form = new FormData();
    form.append("video", video);
    form.append("telemetry", telemetry);
    return request<Job>("/videos", { method: "POST", body: form });
  },
  simulate: (sim: Simulation) => post<Job>("/simulate", sim),
  chat: (videoId: string, question: string) => post<ChatReply>("/chat", { video_id: videoId, question }),
};
