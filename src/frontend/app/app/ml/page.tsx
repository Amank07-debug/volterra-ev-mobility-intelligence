import type { Metadata } from "next";
import { MlView } from "@/components/views/MlView";

export const metadata: Metadata = { title: "ML Intelligence" };

export default function Page() {
  return <MlView />;
}
