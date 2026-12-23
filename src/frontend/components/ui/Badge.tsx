import { AlertOctagon, AlertTriangle, CheckCircle2, CircleDot, Clock, Wrench, XCircle, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { titleCase } from "@/lib/format";

type Tone = "good" | "warning" | "serious" | "critical" | "neutral" | "info";

const TONES: Record<Tone, string> = {
  good: "bg-[#e6f6e9] text-[#0a6b1c] dark:bg-[#0f2a17] dark:text-[#6fe07a]",
  warning: "bg-[#fff4d6] text-[#7a5200] dark:bg-[#2e2408] dark:text-[#fbc94a]",
  serious: "bg-[#fde9df] text-[#9a3d10] dark:bg-[#33190c] dark:text-[#f5a27a]",
  critical: "bg-[#fde4e4] text-[#a51d1e] dark:bg-[#361314] dark:text-[#ff8a8a]",
  neutral: "bg-surface-2 text-muted",
  info: "bg-[#e5effc] text-[#1a5bb0] dark:bg-[#11233a] dark:text-[#8cc2ff]",
};

export function Badge({ tone = "neutral", icon: Icon, children }: { tone?: Tone; icon?: LucideIcon; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium ${TONES[tone]}`}>
      {Icon && <Icon className="h-3 w-3" aria-hidden />}
      {children}
    </span>
  );
}

const BAND: Record<string, [Tone, LucideIcon, string]> = {
  healthy: ["good", CheckCircle2, "Healthy"],
  attention: ["warning", AlertTriangle, "Attention"],
  action_required: ["critical", AlertOctagon, "Action required"],
};
export function BandBadge({ band }: { band: string | null | undefined }) {
  const [tone, icon, label] = BAND[band ?? ""] ?? ["neutral", CircleDot, titleCase(band ?? "unknown")];
  return (
    <Badge tone={tone} icon={icon}>
      {label}
    </Badge>
  );
}

const RISK: Record<string, [Tone, LucideIcon]> = {
  LOW: ["good", CheckCircle2],
  MEDIUM: ["warning", AlertTriangle],
  HIGH: ["critical", AlertOctagon],
};
export function RiskBadge({ level, prefix = "" }: { level: string | null | undefined; prefix?: string }) {
  if (!level) return <Badge>n/a</Badge>;
  const [tone, icon] = RISK[level] ?? ["neutral", CircleDot];
  return (
    <Badge tone={tone} icon={icon}>
      {prefix}
      {titleCase(level.toLowerCase())}
    </Badge>
  );
}

const STATUS: Record<string, [Tone, LucideIcon]> = {
  completed: ["good", CheckCircle2],
  active: ["good", CheckCircle2],
  resolved: ["good", CheckCircle2],
  delayed: ["warning", Clock],
  in_progress: ["info", Clock],
  maintenance: ["serious", Wrench],
  cancelled: ["critical", XCircle],
  retired: ["neutral", XCircle],
  scheduled: ["info", CircleDot],
  low: ["good", CircleDot],
  medium: ["warning", AlertTriangle],
  high: ["serious", AlertTriangle],
  critical: ["critical", AlertOctagon],
};
export function StatusBadge({ status }: { status: string | null | undefined }) {
  const s = (status ?? "unknown").toLowerCase();
  const [tone, icon] = STATUS[s] ?? ["neutral", CircleDot];
  return (
    <Badge tone={tone} icon={icon}>
      {titleCase(s)}
    </Badge>
  );
}
