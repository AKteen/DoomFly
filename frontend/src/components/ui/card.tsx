import type { LucideIcon } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";

export function Card({ className, ...props }: ComponentProps<"section">) {
  return <section className={cn("rounded-[7px] border border-border bg-surface", className)} {...props} />;
}

export function CardHeader({
  icon: Icon,
  title,
  action,
  className,
  iconClassName,
}: {
  icon?: LucideIcon;
  title: ReactNode;
  action?: ReactNode;
  className?: string;
  iconClassName?: string;
}) {
  return (
    <header className={cn("flex items-center justify-between gap-3 pt-4 pb-3", className)}>
      <h2 className="flex items-center gap-2 text-sm font-bold">
        {Icon && <Icon className={cn("size-4 text-accent", iconClassName)} aria-hidden />}
        {title}
      </h2>
      {action}
    </header>
  );
}
