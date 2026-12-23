import type { Metadata } from "next";
import { BusDetailView } from "@/components/views/BusDetailView";

export const metadata: Metadata = { title: "Bus detail" };

export default async function Page({ params }: PageProps<"/app/fleet/[busId]">) {
  const { busId } = await params;
  return <BusDetailView busId={busId} />;
}
