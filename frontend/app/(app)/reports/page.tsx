"use client";

import { useCallback, useEffect, useState } from "react";
import { api, downloadFile } from "@/lib/api";
import { Spinner, Empty, useToast } from "@/lib/ui";
import { fmtDate } from "@/lib/format";
import { Download, BarChart3 } from "lucide-react";

// Minimal inline bar chart (no external deps) — pure CSS widths from real data.
function BarRow({ label, value, max, suffix = "" }: { label: string; value: number; max: number; suffix?: string }) {
  const pct = max > 0 ? Math.round((value / max) * 100) : 0;
  return (
    <div className="flex items-center gap-2 text-sm">
      <span className="w-40 truncate text-slate-600" title={label}>{label}</span>
      <div className="flex-1 bg-slate-100 rounded h-4 overflow-hidden">
        <div
          className={`h-full rounded ${pct < 80 ? "bg-amber-400" : "bg-blue-500"}`}
          style={{ width: `${Math.max(pct, 2)}%` }}
        />
      </div>
      <span className="w-14 text-right font-medium text-navy">{value}{suffix}</span>
    </div>
  );
}

export default function ReportsPage() {
  const [month, setMonth] = useState(1);
  const [year, setYear] = useState(2026);
  const [tab, setTab] = useState<"coverage" | "workload" | "offs" | "util">("coverage");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const toast = useToast();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      if (tab === "coverage") setData(await api(`/reports/coverage?month=${month}&year=${year}`));
      else if (tab === "workload") setData(await api(`/reports/workload?month=${month}&year=${year}`));
      else if (tab === "offs") setData(await api(`/reports/weekly-offs?month=${month}&year=${year}`));
      else setData(await api(`/reports/utilisation?month=${month}&year=${year}`));
    } catch (e: any) { toast.push("error", e.message); setData(null); }
    finally { setLoading(false); }
  }, [tab, month, year, toast]);

  useEffect(() => { load(); }, [load]);

  async function exportReport() {
    setExporting(true);
    try {
      await downloadFile(`/reports/export?format=xlsx&month=${month}&year=${year}`, `reports-${year}-${month}.xlsx`);
      toast.push("success", "Excel report downloaded.");
    } catch (e: any) { toast.push("error", e.message); }
    finally { setExporting(false); }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-navy">Reports</h1>
          <p className="text-sm text-slate-500">Coverage, workload, weekly-off fairness and utilisation.</p>
        </div>
        <div className="flex gap-2 items-center">
          <select className="input !w-36" value={month} onChange={(e) => setMonth(Number(e.target.value))}>
            {["January","February","March","April","May","June","July","August","September","October","November","December"]
              .map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
          </select>
          <select className="input !w-24" value={year} onChange={(e) => setYear(Number(e.target.value))}>
            {[2025, 2026, 2027].map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
          <button className="btn-secondary" onClick={exportReport} disabled={exporting}>
            <Download className="w-4 h-4" /> {exporting ? "Exporting…" : "Export Excel"}
          </button>
        </div>
      </div>

      <div className="flex gap-1 border-b border-slate-200">
        {([
          ["coverage", "Coverage"],
          ["workload", "Workload"],
          ["offs", "Weekly-off fairness"],
          ["util", "Utilisation"],
        ] as const).map(([k, label]) => (
          <button key={k} onClick={() => setTab(k)}
            className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
              tab === k ? "border-accent text-accent" : "border-transparent text-slate-500 hover:text-slate-700"
            }`}>{label}</button>
        ))}
      </div>

      {loading ? <Spinner /> : !data ? <Empty text="No data." /> : (
        <div className="space-y-4">
          {tab === "coverage" && (
            <>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <div className="card p-3"><p className="text-xs text-slate-500">Total required slots</p>
                  <p className="text-xl font-bold text-navy">{data.total_required_slots}</p></div>
                <div className="card p-3"><p className="text-xs text-slate-500">Operating days</p>
                  <p className="text-xl font-bold text-navy">{data.operating_days}</p></div>
                <div className="card p-3"><p className="text-xs text-slate-500">In-scope brand×process</p>
                  <p className="text-xl font-bold text-navy">{data.brand_processes.length}</p></div>
                <div className="card p-3"><p className="text-xs text-slate-500">Eligible employees</p>
                  <p className="text-xl font-bold text-navy">{data.eligible_employees}</p></div>
              </div>
              <div className="card p-4 space-y-2">
                <h2 className="text-sm font-semibold text-navy flex items-center gap-1.5 mb-2">
                  <BarChart3 className="w-4 h-4 text-accent" /> Required slots per brand · process
                </h2>
                {data.brand_processes.map((bp: any) => (
                  <BarRow key={bp.brand_process_id} label={`${bp.brand_name} · ${bp.process_name}`} value={bp.required_slots} max={data.total_required_slots || 1} />
                ))}
              </div>
            </>
          )}

          {tab === "workload" && (
            <>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <div className="card p-3"><p className="text-xs text-slate-500">Total working days</p>
                  <p className="text-xl font-bold text-navy">{data.total_working_days}</p></div>
                <div className="card p-3"><p className="text-xs text-slate-500">Avg days / employee</p>
                  <p className="text-xl font-bold text-navy">{data.avg_days_per_employee}</p></div>
                <div className="card p-3"><p className="text-xs text-slate-500">Min / Max days</p>
                  <p className="text-xl font-bold text-navy">{data.min_days} / {data.max_days}</p></div>
                <div className="card p-3"><p className="text-xs text-slate-500">Std deviation</p>
                  <p className="text-xl font-bold text-navy">{data.stddev}</p></div>
              </div>
              <div className="card p-4 space-y-2">
                <h2 className="text-sm font-semibold text-navy mb-2">Working days per employee</h2>
                {data.employees.map((e: any) => (
                  <BarRow key={e.employee_id} label={e.employee_name} value={e.working_days} max={data.max_days || 1} />
                ))}
              </div>
            </>
          )}

          {tab === "offs" && (
            <div className="card p-4 space-y-2">
              <h2 className="text-sm font-semibold text-navy mb-2">Weekly-off days per employee</h2>
              {data.employees.map((e: any) => (
                <BarRow key={e.employee_id} label={e.employee_name} value={e.off_days} max={data.max_off_days || 1} />
              ))}
            </div>
          )}

          {tab === "util" && (
            <>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <div className="card p-3"><p className="text-xs text-slate-500">Operating days</p>
                  <p className="text-xl font-bold text-navy">{data.operating_days}</p></div>
                <div className="card p-3"><p className="text-xs text-slate-500">Avg utilisation</p>
                  <p className="text-xl font-bold text-navy">{data.avg_utilisation}%</p></div>
                <div className="card p-3"><p className="text-xs text-slate-500">Active employees</p>
                  <p className="text-xl font-bold text-navy">{data.employees.length}</p></div>
                <div className="card p-3"><p className="text-xs text-slate-500">Avg workload/week</p>
                  <p className="text-xl font-bold text-navy">{data.avg_weekly_workload}</p></div>
              </div>
              <div className="card p-4 space-y-2">
                <h2 className="text-sm font-semibold text-navy mb-2">Utilisation vs weekly capacity</h2>
                {data.employees.map((e: any) => (
                  <div key={e.employee_id} className="flex items-center gap-2 text-sm">
                    <span className="w-40 truncate text-slate-600">{e.employee_name}</span>
                    <div className="flex-1 bg-slate-100 rounded h-4 overflow-hidden relative">
                      <div className="h-full bg-blue-500 rounded" style={{ width: `${e.utilisation}%` }} />
                    </div>
                    <span className="w-24 text-right text-slate-600">{e.working_days}d / {e.weekly_capacity}d cap</span>
                    <span className="w-12 text-right font-medium text-navy">{e.utilisation}%</span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
