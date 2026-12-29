import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

const tones = {
  neutral: "bg-border-strong text-fg",
  accent: "bg-accent text-on-accent",
  danger: "bg-danger text-on-danger",
  warning: "bg-warning text-on-warning",
  info: "bg-info text-on-info",
  success: "bg-success text-on-success",
};

export type Tone = keyof typeof tones;

export function Badge({ tone = "neutral", className, ...props }: ComponentProps<"span"> & { tone?: Tone }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-[7px] px-1.5 py-0.5 text-2xs font-bold leading-4 [&_svg]:size-3",
        tones[tone],
        className,
      )}
      {...props}
    />
  );
}
