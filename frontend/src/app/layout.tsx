import type { Metadata } from "next";
import "./globals.css";
import { TopNav } from "@/components";

export const metadata: Metadata = {
  title: "AI Mail — Intelligent Email Reply & Evaluation",
  description:
    "End-to-end AI pipeline that drafts customer email replies, screens them through multi-layer safety guardrails, and evaluates quality across four metrics.",
  keywords: ["AI email", "LLM", "email automation", "guardrails", "evaluation"],
  openGraph: {
    title: "AI Mail — Intelligent Email Reply & Evaluation",
    description:
      "Automated customer email replies with safety guardrails and live quality evaluation.",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <TopNav />
        {/* Push content below the fixed 64px nav */}
        <main className="pt-16">{children}</main>
      </body>
    </html>
  );
}
