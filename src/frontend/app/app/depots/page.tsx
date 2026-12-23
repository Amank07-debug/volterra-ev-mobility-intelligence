import type { Metadata } from "next";
import { DepotsView } from "@/components/views/DepotsView";

export const metadata: Metadata = { title: "Depots" };

export default function Page() {
  return <DepotsView />;
}
