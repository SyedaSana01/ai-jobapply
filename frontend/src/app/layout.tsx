import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI JobApply — Job Search & Application Automation Platform",
  description:
    "Multi-portal AI job discovery, relevance scoring, compliant application automation, resume management, and continuous Excel application tracking.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
