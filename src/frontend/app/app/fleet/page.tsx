import type { Metadata } from "next";
import { FleetView } from "@/components/views/FleetView";

export const metadata: Metadata = { title: "Fleet" };

export default function Page() {
  return <FleetView />;
}
