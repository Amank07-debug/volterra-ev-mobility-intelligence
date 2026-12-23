import type { Metadata } from "next";
import { Suspense } from "react";
import { AppShell } from "@/components/app/AppShell";
import { themeInitScript } from "@/components/app/ThemeProvider";

export const metadata: Metadata = {
  title: { default: "Analytics", template: "%s · VOLTERRA Analytics" },
};

export default function AppLayout({ children }: LayoutProps<"/app">) {
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      <Suspense fallback={<div className="min-h-screen bg-bg" />}>
        <AppShell>{children}</AppShell>
      </Suspense>
    </>
  );
}
