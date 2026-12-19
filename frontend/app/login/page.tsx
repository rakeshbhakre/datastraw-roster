"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, setToken, setUser } from "@/lib/api";
import { useToast } from "@/lib/ui";
import { ShieldCheck } from "lucide-react";

const DEMO = [
  ["manager@datastraw.test", "Manager123!", "Operations Manager"],
  ["admin@datastraw.test", "Admin123!", "Administrator"],
  ["lead@datastraw.test", "Lead123!", "Pod Lead"],
  ["employee@datastraw.test", "Employee123!", "Employee"],
];

export default function LoginPage() {
  const [email, setEmail] = useState("manager@datastraw.test");
  const [password, setPassword] = useState("Manager123!");
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  const toast = useToast();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await api<{ access_token: string; user: any }>("/auth/login", {
        method: "POST",
        body: { email, password },
      });
      setToken(res.access_token);
      setUser(res.user);
      router.push("/dashboard");
    } catch (err: any) {
      toast.push("error", err.message || "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen grid lg:grid-cols-2">
      <div className="hidden lg:flex flex-col justify-between bg-navy text-white p-12">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-6 h-6 text-blue-400" />
          <span className="font-bold tracking-tight text-lg">DATASTRAW — SMART ROSTER</span>
        </div>
        <div>
          <h1 className="text-3xl font-bold leading-snug mb-4">
            Constraint-optimised
            <br />
            workforce rostering
          </h1>
          <p className="text-slate-300 text-sm leading-relaxed max-w-md">
            Monthly rosters generated with Google OR-Tools CP-SAT, independently validated
            against coverage, leave, calendars and workload rules — then approved and
            published through a gated workflow.
          </p>
          <ul className="mt-6 space-y-2 text-sm text-slate-300">
            <li>• 36 employees · 20 brands · 6 processes · 5 pods</li>
            <li>• ~80% single-resource brands with a shared backup pool</li>
            <li>• Hard-constraint scheduling with explainable diagnostics</li>
          </ul>
        </div>
        <p className="text-xs text-slate-500">DATASTRAW AI + Tech Internship Assessment</p>
      </div>

      <div className="flex items-center justify-center p-8 bg-white">
        <form onSubmit={submit} className="w-full max-w-sm">
          <h2 className="text-xl font-bold text-navy mb-1">Sign in</h2>
          <p className="text-sm text-slate-500 mb-6">
            Use the demo accounts below or your own credentials.
          </p>
          <label className="label">Email</label>
          <input
            className="input mb-4"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <label className="label">Password</label>
          <input
            className="input mb-5"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <button className="btn-primary w-full justify-center" disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
          </button>

          <div className="mt-6 border-t border-slate-200 pt-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
              Demo accounts
            </p>
            <div className="space-y-1">
              {DEMO.map(([em, pw, role]) => (
                <button
                  key={em}
                  type="button"
                  onClick={() => { setEmail(em); setPassword(pw); }}
                  className="w-full text-left text-xs px-2 py-1.5 rounded hover:bg-slate-50 border border-slate-100 flex justify-between"
                >
                  <span className="text-slate-600 font-mono">{em}</span>
                  <span className="text-slate-400">{role}</span>
                </button>
              ))}
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
