import buzz from "@/assets/buzz-mark.png";
import mark from "@/assets/doomfly-mark.png";
import { cn } from "@/lib/utils";

export function LogoMark({ className }: { className?: string }) {
  return <img src={mark} alt="" aria-hidden width={640} height={220} className={cn("theme-mark h-auto select-none", className)} draggable={false} />;
}

export function BuzzMark({ className, themed = true }: { className?: string; themed?: boolean }) {
  return <img src={buzz} alt="" aria-hidden width={797} height={350} className={cn(themed && "theme-mark", "h-auto select-none", className)} draggable={false} />;
}

export function Wordmark({ className }: { className?: string }) {
  return <span className={cn("font-wordmark leading-none font-bold tracking-[0.04em] uppercase", className)}>Doomfly</span>;
}
