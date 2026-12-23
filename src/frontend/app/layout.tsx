import type { Metadata, Viewport } from "next";
import { Inter, Space_Grotesk } from "next/font/google";
import "./globals.css";

const inter = Inter({ variable: "--font-inter", subsets: ["latin"], display: "swap" });
const grotesk = Space_Grotesk({ variable: "--font-grotesk", subsets: ["latin"], display: "swap" });

export const metadata: Metadata = {
  title: { default: "VOLTERRA — EV Mobility Intelligence", template: "%s · VOLTERRA" },
  description: "Every Trip. Every Bus. One Intelligent View. Operations, fleet, energy, ML and AI analytics for an electric-bus network.",
};

export const viewport: Viewport = {
  themeColor: "#050505",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${inter.variable} ${grotesk.variable} antialiased`} suppressHydrationWarning>
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
