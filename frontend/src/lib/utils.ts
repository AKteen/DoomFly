import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

const twMerge = extendTailwindMerge({ extend: { classGroups: { "font-size": [{ text: ["2xs"] }] } } });

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** Frame timestamps are naive local times, so read them without timezone conversion. */
export function clock(ts: string | null | undefined) {
  if (!ts) return "--:-- --";
  const [hourText, minute, second] = ts.slice(11, 19).split(":");
  const hour = Number(hourText);
  const suffix = hour >= 12 ? "PM" : "AM";
  const hour12 = hour % 12 || 12;
  return `${hour12}:${minute}:${second} ${suffix}`;
}

/** Under an hour, show a relative age. After that, a readable date and time. */
export function listedAt(iso: string, now = Date.now()) {
  const then = new Date(iso).getTime();
  const mins = Math.floor((now - then) / 60_000);
  if (mins < 1) return "just now";
  if (mins <= 60) return mins === 60 ? "1 hr ago" : `${mins} min ago`;
  return new Date(iso).toLocaleString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function zoneLabel(zone: string | null | undefined) {
  if (!zone) return "Unknown";
  const text = zone.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}
