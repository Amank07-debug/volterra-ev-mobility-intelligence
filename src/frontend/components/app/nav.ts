import {
  BatteryCharging,
  BarChart3,
  Brain,
  Building2,
  Bus,
  DollarSign,
  Gauge,
  LayoutDashboard,
  MessageSquareText,
  Route,
  Users,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
}

export const NAV: NavItem[] = [
  { href: "/app", label: "Overview", icon: LayoutDashboard },
  { href: "/app/operations", label: "Operations", icon: Gauge },
  { href: "/app/routes", label: "Routes", icon: Route },
  { href: "/app/fleet", label: "Fleet", icon: Bus },
  { href: "/app/depots", label: "Depots", icon: Building2 },
  { href: "/app/customers", label: "Customers", icon: Users },
  { href: "/app/finance", label: "Finance", icon: DollarSign },
  { href: "/app/energy", label: "Energy", icon: BatteryCharging },
  { href: "/app/ml", label: "ML Intelligence", icon: Brain },
  { href: "/app/analyst", label: "AI Analyst", icon: MessageSquareText },
  { href: "/app/powerbi", label: "Power BI", icon: BarChart3 },
];

export function activeNav(pathname: string): NavItem | undefined {
  if (pathname === "/app") return NAV[0];
  return NAV.slice(1).find((n) => pathname === n.href || pathname.startsWith(`${n.href}/`));
}
