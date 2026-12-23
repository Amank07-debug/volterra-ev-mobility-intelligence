import type { Metadata } from "next";
import { RouteDetailView } from "@/components/views/RouteDetailView";

export const metadata: Metadata = { title: "Route detail" };

export default async function Page({ params }: PageProps<"/app/routes/[routeId]">) {
  const { routeId } = await params;
  return <RouteDetailView routeId={routeId} />;
}
