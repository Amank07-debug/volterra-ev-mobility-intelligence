import type { Metadata } from "next";
import { EnergyView } from "@/components/views/EnergyView";

export const metadata: Metadata = { title: "Energy" };

export default function Page() {
  return <EnergyView />;
}
