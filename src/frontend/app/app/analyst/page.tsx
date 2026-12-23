import type { Metadata } from "next";
import { AnalystView } from "@/components/views/AnalystView";

export const metadata: Metadata = { title: "AI Analyst" };

export default function Page() {
  return <AnalystView />;
}
