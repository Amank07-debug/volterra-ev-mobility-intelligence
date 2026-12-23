import type { Metadata } from "next";
import { PowerBiView } from "@/components/views/PowerBiView";

export const metadata: Metadata = { title: "Power BI" };

export default function Page() {
  return <PowerBiView />;
}
