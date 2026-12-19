"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useToast } from "@/lib/ui";
import { Badge } from "@/lib/format";
import { Save, Database, KeyRound, Info } from "lucide-react";

export default function SettingsPage() {
  const [user, setUser] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [rules, setRules] = useState<any>(null);
  const [saving, setSaving] = useState(false);
  const toast = useToast();

  useEffect(() => {
    try { setUser(JSON.parse(localStorage.getItem("roster_user") || "null")); } catch {}
    api("/health").then(setHealth).catch(() => {});
    // Business rules are server-configured; expose read-only snapshot for transparency
    setRules({
      default_solver_time_limit_s: 60,
      soft_weights: {
        preferred_weekly_off: 30,
        workload_balance: 25,
        off_fairness: 20,
        consecutive_days: 15,
        churn: 10,
      },
      note: "Weights are configurable in backend/app/scheduler.py (see docs/SCHEDULING_LOGIC.md).",
    });
  }, []);

  return (
    <div className="space-y-4 max-w-3xl">
      <div>
        <h1 className="text-xl font-bold text-navy">Settings</h1>
        <p className="text-sm text-slate-500">Account, environment and scheduling configuration.</p>
      </div>

      <div className="card p-4">
        <h2 className="text-sm font-semibold text-navy flex items-center gap-1.5 mb-3">
          <KeyRound className="w-4 h-4 text-accent" /> Account
        </h2>
        <div className="grid grid-cols-2 gap-3 text-sm">
          <div><p className="label">Name</p><p className="text-slate-700">{user?.full_name || "—"}</p></div>
          <div><p className="label">Email</p><p className="text-slate-700">{user?.email || "—"}</p></div>
          <div><p className="label">Role</p><p className="text-slate-700 capitalize">{user?.role?.replace("_", " ") || "—"}</p></div>
          <div><p className="label">Access</p>
            <p className="text-slate-700">
              {user?.role === "admin" ? "Full administrative access"
                : user?.role === "manager" ? "Roster generation, approval, publishing, org management"
                : user?.role === "pod_lead" ? "Read + leave requests for your pod"
                : "Read-only roster access"}
            </p>
          </div>
        </div>
      </div>

      <div className="card p-4">
        <h2 className="text-sm font-semibold text-navy flex items-center gap-1.5 mb-3">
          <Database className="w-4 h-4 text-accent" /> Environment
        </h2>
        <div className="text-sm space-y-1.5 text-slate-600">
          <p>API health: {health ? <Badge value="ok" /> : "checking…"}</p>
          {health && <p className="text-xs text-slate-400">{JSON.stringify(health)}</p>}
          <p className="text-xs text-slate-400">
            Backend proxied via Next.js rewrites (API_URL). Auth: JWT (HS256) with bcrypt password hashing.
          </p>
        </div>
      </div>

      <div className="card p-4">
        <h2 className="text-sm font-semibold text-navy flex items-center gap-1.5 mb-3">
          <Info className="w-4 h-4 text-accent" /> Scheduling weights (read-only snapshot)
        </h2>
        {rules && (
          <div className="text-sm space-y-2">
            <div className="grid grid-cols-2 gap-2">
              {Object.entries(rules.soft_weights).map(([k, v]) => (
                <div key={k} className="flex justify-between border-b border-slate-100 pb-1">
                  <span className="text-slate-600">{String(k).replace(/_/g, " ")}</span>
                  <span className="font-medium text-navy">{String(v)}</span>
                </div>
              ))}
            </div>
            <p className="text-xs text-slate-400">{rules.note}</p>
          </div>
        )}
      </div>
    </div>
  );
}
