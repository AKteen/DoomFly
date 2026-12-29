import {
  Bike,
  Car,
  CircleHelp,
  Info,
  MapPinOff,
  Moon,
  Repeat,
  RotateCcw,
  ShieldAlert,
  Timer,
  TriangleAlert,
  Truck,
  User,
  type LucideIcon,
} from "lucide-react";
import type { Tone } from "@/components/ui/badge";
import type { ObjectType, Severity } from "@/lib/api";

export const OBJECT_ICONS: Record<ObjectType, LucideIcon> = {
  person: User,
  car: Car,
  bike: Bike,
  truck: Truck,
  other: CircleHelp,
};

export const OBJECT_TYPES = Object.keys(OBJECT_ICONS) as ObjectType[];

export const RULES: Record<string, { label: string; icon: LucideIcon }> = {
  night_person: { label: "Night person", icon: Moon },
  loitering: { label: "Loitering", icon: Timer },
  repeat_passing: { label: "Repeat passing", icon: Repeat },
  repeat_vehicle: { label: "Repeat vehicle", icon: RotateCcw },
  unknown_area: { label: "Unknown area", icon: MapPinOff },
};

export const SEVERITY: Record<Severity, { label: string; tone: Tone; icon: LucideIcon }> = {
  high: { label: "High", tone: "danger", icon: ShieldAlert },
  medium: { label: "Medium", tone: "warning", icon: TriangleAlert },
  low: { label: "Low", tone: "info", icon: Info },
};
