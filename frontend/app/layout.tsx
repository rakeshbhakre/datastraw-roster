import type { Metadata } from "next";
import "./globals.css";
import { ToastProvider } from "@/lib/ui";

export const metadata: Metadata = {
  title: "DATASTRAW — Smart Roster",
  description: "Constraint-optimised workforce rostering: CP-SAT scheduling, independent validation, coverage-first operations.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <ToastProvider>{children}</ToastProvider>
      </body>
    </html>
  );
}
