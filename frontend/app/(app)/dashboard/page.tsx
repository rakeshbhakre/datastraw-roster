"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Stat, Spinner, Empty } from "@/lib/ui";
import { Badge, fmtDateTime, fmtDate } from "@/lib/format";
import {
  Users, Tag, Boxes, Workflow, CalendarCheck, AlertTriangle,
  CalendarOff, PartyPopper, ArrowRight,
} from "lucide-react";

export default function DashboardPage() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api("/dashboard").then(setData).catch((e) => setErr(e.message));
  }, []);

  if (err) return <p className="text-red-600 text-sm">{err}</p>;
  if (!data) return <Spinner label="Loading dashboard…" />;

  const cs = data.current_roster || data.latest_roster;
  const cov = data.coverage || {};
  const covPct =
    cov.pct != null
      ? Math.round(cov.pct)
      : cov.total_slots > 0
        ? Math.round((cov.covered_slots / cov.total_slots) * 100)
        : 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-navy">Overview</h1>
        <p className="text-sm text-slate-500">
          Operational snapshot derived from live database records.
        </p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
        <Stat label="Employees" value={data.employees} sub={`${data.active_employees} active`} />
        <Stat label="Brands" value={data.brands} sub={`${data.active_brands} active`} />
        <Stat label="Pods" value={data.pods} />
        <Stat label="Processes" value={data.processes} sub={`${data.active_processes} active`} />
        <Stat
          label="Coverage"
          value={`${covPct}%`}
          sub={cov.total_slots ? `${cov.covered_slots}/${cov.total_slots} slots` : "latest roster"}
          tone={covPct >= 95 ? "text-emerald-600" : covPct >= 80 ? "text-amber-600" : "text-red-600"}
        />
        <Stat
          label="Critical conflicts"
          value={data.unresolved_critical}
          tone={data.unresolved_critical > 0 ? "text-red-600" : "text-emerald-600"}
        />
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        {/* Current roster */}
        <div className="card p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-navy flex items-center gap-1.5">
              <CalendarCheck className="w-4 h-4 text-accent" /> Current roster
            </h2>
            {cs && <Badge value={cs.status} />}
          </div>
          {cs ? (
            <div className="text-sm space-y-1.5 text-slate-600">
              <p className="font-medium text-navy">{cs.label}</p>
              <p>Solver: <Badge value={cs.solver_status} /></p>
              <p>Version v{cs.version} · generated {fmtDateTime(cs.generated_at)}</p>
              {cs.published_at && <p className="text-emerald-600">Published {fmtDateTime(cs.published_at)}</p>}
              <Link href={`/roster/${cs.id}`} className="btn-primary mt-2 inline-flex">
                Open roster <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          ) : (
            <Empty
              text="No roster generated yet for the current cycle."
              action={
                <Link href="/roster" className="btn-primary">Generate roster</Link>
              }
            />
          )}
        </div>

        {/* Activity */}
        <div className="card p-4 lg:col-span-2">
          <h2 className="text-sm font-semibold text-navy mb-3">Recent roster activity</h2>
          {data.recent_activity.length === 0 ? (
            <Empty text="No activity recorded yet." />
          ) : (
            <ul className="space-y-2">
              {data.recent_activity.map((a: any) => (
                <li key={a.id} className="flex items-start gap-2 text-sm border-b border-slate-100 pb-2 last:border-0">
                  <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-slate-100 text-slate-500 shrink-0">
                    {a.action}
                  </span>
                  <span className="text-slate-600 flex-1">{a.entity_name}</span>
                  <span className="text-xs text-slate-400 shrink-0">{fmtDateTime(a.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        {/* Leave requests */}
        <div className="card p-4">
          <h2 className="text-sm font-semibold text-navy flex items-center gap-1.5 mb-3">
            <CalendarOff className="w-4 h-4 text-amber-500" /> Pending leaves
            <span className="ml-auto text-xs font-bold text-amber-600">{data.pending_leaves}</span>
          </h2>
          {data.pending_leave_requests.length === 0 ? (
            <Empty text="No pending leave requests." />
          ) : (
            <ul className="space-y-2">
              {data.pending_leave_requests.map((l: any) => (
                <li key={l.id} className="text-sm flex justify-between items-center">
                  <span className="text-slate-600">{l.employee_name}</span>
                  <span className="text-xs text-slate-400">{fmtDate(l.start_date)}</span>
                </li>
              ))}
            </ul>
          )}
          <Link href="/leaves" className="text-xs text-accent hover:underline mt-2 inline-block">
            Manage leaves →
          </Link>
        </div>

        {/* Holidays */}
        <div className="card p-4">
          <h2 className="text-sm font-semibold text-navy flex items-center gap-1.5 mb-3">
            <PartyPopper className="w-4 h-4 text-purple-500" /> Upcoming holidays
          </h2>
          {data.upcoming_holidays.length === 0 ? (
            <Empty text="No upcoming holidays configured." />
          ) : (
            <ul className="space-y-2">
              {data.upcoming_holidays.map((h: any) => (
                <li key={h.id} className="text-sm flex justify-between items-center">
                  <span className="text-slate-600">{h.holiday_name}</span>
                  <span className="text-xs text-slate-400">{fmtDate(h.holiday_date)}</span>
                </li>
              ))}
            </ul>
          )}
          <Link href="/holidays" className="text-xs text-accent hover:underline mt-2 inline-block">
            Manage holidays →
          </Link>
        </div>

        {/* Entity mini-stats */}
        <div className="card p-4">
          <h2 className="text-sm font-semibold text-navy mb-3">Organisation</h2>
          <ul className="space-y-2.5 text-sm">
            {[
              [Users, `${data.employees} employees`, `${data.active_employees} active`, "/employees"],
              [Tag, `${data.brands} brands`, `${data.active_brands} active`, "/brands"],
              [Boxes, `${data.pods} pods`, "with pod leads", "/pods"],
              [Workflow, `${data.processes} processes`, `${data.active_processes} active`, "/processes"],
            ].map(([Icon, title, sub, href]: any) => (
              <li key={href}>
                <Link href={href} className="flex items-center gap-2.5 hover:bg-slate-50 rounded px-1 py-1">
                  <Icon className="w-4 h-4 text-slate-400" />
                  <span className="text-slate-700">{title}</span>
                  <span className="text-xs text-slate-400 ml-auto">{sub}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Critical conflicts banner */}
      {data.unresolved_critical > 0 && (
        <div className="card p-4 border-red-200 bg-red-50 flex items-center gap-3">
          <AlertTriangle className="w-5 h-5 text-red-600" />
          <div className="text-sm">
            <p className="font-semibold text-red-700">
              {data.unresolved_critical} unresolved critical conflict(s)
            </p>
            <p className="text-red-600">Publishing is blocked until all critical issues are resolved.</p>
          </div>
          <Link href="/conflicts" className="btn-danger ml-auto">Open conflict centre</Link>
        </div>
      )}
    </div>
  );
}
