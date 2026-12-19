"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Spinner, Empty, useToast, Modal } from "@/lib/ui";
import { Badge, fmtDateTime, fmtDate } from "@/lib/format";
import { CalendarPlus, PlayCircle, ArrowRight, RefreshCw } from "lucide-react";

const MONTHS = ["January","February","March","April","May","June",
  "July","August","September","October","November","December"];

export default function RosterListPage() {
  const [rosters, setRosters] = useState<any[]>([]);
  const [pods, setPods] = useState<any[]>([]);
  const [brands, setBrands] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [genOpen, setGenOpen] = useState(false);
  const [month, setMonth] = useState(1);
  const [year, setYear] = useState(2026);
  const [podId, setPodId] = useState("");
  const [brandIds, setBrandIds] = useState<string[]>([]);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [staffing, setStaffing] = useState<any>(null);
  const toast = useToast();

  const load = useCallback(async () => {
    try {
      const [r, p, b] = await Promise.all([
        api<any[]>("/rosters"),
        api<any[]>("/pods"),
        api<any[]>("/brands"),
      ]);
      setRosters(r); setPods(p); setBrands(b);
    } catch (e: any) { toast.push("error", e.message); }
    finally { setLoading(false); }
  }, [toast]);

  useEffect(() => { load(); }, [load]);

  async function preview() {
    try {
      const data = await api<any>(`/reports/coverage?month=${month}&year=${year}`);
      setStaffing(data);
    } catch (e: any) { toast.push("error", e.message); }
  }

  async function generate() {
    setRunning(true);
    setResult(null);
    try {
      const body: any = { month, year };
      if (podId) body.pod_id = Number(podId);
      if (brandIds.length) body.brand_ids = brandIds.map(Number);
      const res = await api<any>("/rosters/generate", { method: "POST", body });
      setResult(res);
      if (res.solver_status === "infeasible" || res.solver_status === "unknown") {
        toast.push("error", `Solver returned ${res.solver_status} — see diagnostics below.`);
      } else {
        toast.push("success", `Roster generated (${res.solver_status}) with ${res.assignments?.length ?? 0} rows.`);
        setGenOpen(false);
      }
      await load();
    } catch (e: any) {
      toast.push("error", e.message);
    } finally { setRunning(false); }
  }

  if (loading) return <Spinner label="Loading rosters…" />;

  return (
    <div className="space-y-5">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-navy">Rosters</h1>
          <p className="text-sm text-slate-500">
            Generate monthly rosters with CP-SAT, validate independently, then approve & publish.
          </p>
        </div>
        <button className="btn-primary" onClick={() => setGenOpen(true)}>
          <CalendarPlus className="w-4 h-4" /> Generate monthly roster
        </button>
      </div>

      <div className="card overflow-x-auto">
        {rosters.length === 0 ? (
          <Empty
            text="No rosters yet. Generate your first monthly roster."
            action={<button className="btn-primary" onClick={() => setGenOpen(true)}>Generate roster</button>}
          />
        ) : (
          <table className="w-full min-w-[760px]">
            <thead>
              <tr>
                <th className="th">Period</th>
                <th className="th">Status</th>
                <th className="th">Solver</th>
                <th className="th">Version</th>
                <th className="th">Generated</th>
                <th className="th">Published</th>
                <th className="th text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {rosters.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50">
                  <td className="td font-medium text-navy">
                    <Link href={`/roster/${r.id}`} className="hover:text-accent">
                      {MONTHS[r.month - 1]} {r.year}
                    </Link>
                  </td>
                  <td className="td"><Badge value={r.status} /></td>
                  <td className="td"><Badge value={r.solver_status} /></td>
                  <td className="td">v{r.version}</td>
                  <td className="td text-slate-500">{fmtDateTime(r.generated_at)}</td>
                  <td className="td text-slate-500">{r.published_at ? fmtDateTime(r.published_at) : "—"}</td>
                  <td className="td text-right">
                    <Link href={`/roster/${r.id}`} className="btn-secondary">
                      Open <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Generation dialog */}
      <Modal open={genOpen} title="Generate monthly roster" onClose={() => !running && setGenOpen(false)} width="max-w-2xl">
        <div className="space-y-4">
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="label">Month</label>
              <select className="input" value={month} onChange={(e) => setMonth(Number(e.target.value))}>
                {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Year</label>
              <select className="input" value={year} onChange={(e) => setYear(Number(e.target.value))}>
                {[2025, 2026, 2027].map((y) => <option key={y} value={y}>{y}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Pod scope</label>
              <select className="input" value={podId} onChange={(e) => setPodId(e.target.value)}>
                <option value="">All pods</option>
                {pods.map((p) => <option key={p.id} value={p.id}>{p.pod_name}</option>)}
              </select>
            </div>
          </div>

          <div>
            <label className="label">Brand scope (none selected = all brands)</label>
            <div className="max-h-36 overflow-y-auto border border-slate-200 rounded-md p-2 grid grid-cols-2 gap-1">
              {brands.map((b) => (
                <label key={b.id} className="flex items-center gap-2 text-sm text-slate-600">
                  <input
                    type="checkbox"
                    checked={brandIds.includes(String(b.id))}
                    onChange={(e) =>
                      setBrandIds((prev) =>
                        e.target.checked ? [...prev, String(b.id)] : prev.filter((x) => x !== String(b.id))
                      )
                    }
                  />
                  {b.brand_name}
                </label>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <button className="btn-secondary" onClick={preview}>
              <RefreshCw className="w-4 h-4" /> Preview current staffing
            </button>
            <button className="btn-primary" onClick={generate} disabled={running}>
              <PlayCircle className="w-4 h-4" />
              {running ? "Solving… (CP-SAT)" : "Generate roster"}
            </button>
            {running && (
              <span className="text-xs text-slate-500">
                Building the constraint model — typically a few seconds; hard
                instances up to ~15s.
              </span>
            )}
          </div>

          {staffing && (
            <div className="border border-slate-200 rounded-md p-3 text-sm">
              <p className="font-semibold text-navy mb-2">
                Staffing preview — {MONTHS[month - 1]} {year}
              </p>
              <div className="grid grid-cols-3 gap-2 text-slate-600">
                <span>Operating days: <b>{staffing.operating_days}</b></span>
                <span>Required slots: <b>{staffing.total_required_slots}</b></span>
                <span>Eligible employees: <b>{staffing.eligible_employees}</b></span>
              </div>
              {staffing.brand_processes.length === 0 ? (
                <p className="text-amber-600 mt-2">No active coverage/assignments in scope.</p>
              ) : (
                <table className="w-full mt-2">
                  <thead>
                    <tr><th className="th">Brand</th><th className="th">Process</th><th className="th">Min/day</th><th className="th">Required</th><th className="th">Eligible</th></tr>
                  </thead>
                  <tbody>
                    {staffing.brand_processes.map((bp: any) => (
                      <tr key={bp.brand_process_id}>
                        <td className="td">{bp.brand_name}</td>
                        <td className="td">{bp.process_name}</td>
                        <td className="td">{bp.min_staff}</td>
                        <td className="td">{bp.required_slots}</td>
                        <td className={`td ${bp.eligible_employees === 0 ? "text-red-600 font-medium" : ""}`}>
                          {bp.eligible_employees}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {result && (
            <div className="border border-slate-200 rounded-md p-3 text-sm space-y-2">
              <div className="flex items-center gap-2 flex-wrap">
                <p className="font-semibold text-navy">Solver outcome:</p>
                <Badge value={result.solver_status} />
                <Badge value={result.status} />
                {result.solver_status === "optimal" && (
                  <span className="text-emerald-600 font-medium">
                    objective {result.stats?.objective} — optimal within time limit
                  </span>
                )}
              </div>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-slate-600">
                <span>Variables: <b>{result.stats?.variables ?? "—"}</b></span>
                <span>Demand slots: <b>{result.stats?.demand_slots ?? "—"}</b></span>
                <span>Employees: <b>{result.stats?.employees ?? "—"}</b></span>
                <span>Brands: <b>{result.stats?.brands ?? "—"}</b></span>
              </div>
              {(result.diagnostics?.length ?? 0) > 0 && (
                <div className="max-h-52 overflow-y-auto">
                  <p className="font-semibold text-red-700 mb-1">
                    {result.diagnostics.length} unmet slot(s) — publishing is blocked:
                  </p>
                  <table className="w-full">
                    <thead>
                      <tr><th className="th">Date</th><th className="th">Brand · Process</th><th className="th">Required</th><th className="th">Eligible</th><th className="th">Why</th></tr>
                    </thead>
                    <tbody>
                      {result.diagnostics.slice(0, 50).map((d: any, i: number) => (
                        <tr key={i}>
                          <td className="td">{fmtDate(d.date)}</td>
                          <td className="td">{d.brand_name} · {d.process_name}</td>
                          <td className="td">{d.required}</td>
                          <td className="td">{d.eligible_count}</td>
                          <td className="td text-xs">{Object.entries(d.block_reasons ?? {}).map(([k, v]) => `${k}:${v}`).join(", ") || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {(result.solver_status === "optimal" || result.solver_status === "feasible") && result.id && (
                <Link href={`/roster/${result.id}`} className="btn-primary inline-flex">
                  Open generated roster <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              )}
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
}
