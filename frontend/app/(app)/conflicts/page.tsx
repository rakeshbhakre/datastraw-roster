"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Spinner, Empty, useToast } from "@/lib/ui";
import { Badge, fmtDate } from "@/lib/format";
import { AlertTriangle, Filter } from "lucide-react";

const SEVERITIES = ["", "critical", "warning", "info"];

export default function ConflictsPage() {
  const [rows, setRows] = useState<any[]>([]);
  const [brands, setBrands] = useState<any[]>([]);
  const [processes, setProcesses] = useState<any[]>([]);
  const [emps, setEmps] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [fSev, setFSev] = useState("");
  const [fBrand, setFBrand] = useState("");
  const [fProcess, setFProcess] = useState("");
  const [fEmp, setFEmp] = useState("");
  const [fStatus, setFStatus] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const toast = useToast();

  const load = useCallback(async () => {
    try {
      const [c, b, p, e] = await Promise.all([
        api<any[]>("/conflicts"),
        api<any[]>("/brands"),
        api<any[]>("/processes"),
        api<any[]>("/employees"),
      ]);
      setRows(c); setBrands(b); setProcesses(p); setEmps(e);
    } catch (err: any) { toast.push("error", err.message); }
    finally { setLoading(false); }
  }, [toast]);

  useEffect(() => { load(); }, [load]);

  async function revalidate() {
    setRefreshing(true);
    try {
      const res = await api<any>("/conflicts/revalidate");
      toast.push("success", `Revalidated ${res.affected_rosters} roster(s) — ${res.conflicts} conflicts.`);
      await load();
    } catch (e: any) { toast.push("error", e.message); }
    finally { setRefreshing(false); }
  }

  async function resolve(c: any) {
    try {
      await api(`/conflicts/${c.id}/resolve`, { method: "POST", body: { note: "Resolved by manager" } });
      toast.push("success", "Conflict marked resolved.");
      await load();
    } catch (e: any) { toast.push("error", e.message); }
  }

  const filtered = rows.filter((c) => {
    if (fSev && c.severity !== fSev) return false;
    if (fBrand && c.brand_id !== Number(fBrand)) return false;
    if (fProcess && c.process_id !== Number(fProcess)) return false;
    if (fEmp && c.employee_id !== Number(fEmp)) return false;
    if (fStatus && c.resolution_status !== fStatus) return false;
    return true;
  });

  const counts = {
    critical: rows.filter((c) => c.severity === "critical" && c.resolution_status === "open").length,
    warning: rows.filter((c) => c.severity === "warning" && c.resolution_status === "open").length,
    open: rows.filter((c) => c.resolution_status === "open").length,
  };

  if (loading) return <Spinner label="Loading conflicts…" />;

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-navy">Conflict Centre</h1>
          <p className="text-sm text-slate-500">
            Independent validation findings across all rosters — coverage gaps, leave violations,
            calendar breaches, capacity issues.
          </p>
        </div>
        <button className="btn-secondary" onClick={revalidate} disabled={refreshing}>
          <Filter className="w-4 h-4" /> {refreshing ? "Revalidating…" : "Revalidate all rosters"}
        </button>
      </div>

      <div className="grid grid-cols-3 gap-3">
        <div className="card p-3 text-center">
          <p className="text-2xl font-bold text-red-600">{counts.critical}</p>
          <p className="text-xs text-slate-500">Open critical</p>
        </div>
        <div className="card p-3 text-center">
          <p className="text-2xl font-bold text-amber-600">{counts.warning}</p>
          <p className="text-xs text-slate-500">Open warnings</p>
        </div>
        <div className="card p-3 text-center">
          <p className="text-2xl font-bold text-navy">{counts.open}</p>
          <p className="text-xs text-slate-500">Open total</p>
        </div>
      </div>

      <div className="flex gap-2 flex-wrap">
        <select className="input !w-40" value={fSev} onChange={(e) => setFSev(e.target.value)}>
          <option value="">All severities</option>
          {SEVERITIES.filter(Boolean).map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <select className="input !w-44" value={fBrand} onChange={(e) => setFBrand(e.target.value)}>
          <option value="">All brands</option>
          {brands.map((b) => <option key={b.id} value={b.id}>{b.brand_name}</option>)}
        </select>
        <select className="input !w-44" value={fProcess} onChange={(e) => setFProcess(e.target.value)}>
          <option value="">All processes</option>
          {processes.map((p) => <option key={p.id} value={p.id}>{p.process_name}</option>)}
        </select>
        <select className="input !w-48" value={fEmp} onChange={(e) => setFEmp(e.target.value)}>
          <option value="">All employees</option>
          {emps.map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
        </select>
        <select className="input !w-40" value={fStatus} onChange={(e) => setFStatus(e.target.value)}>
          <option value="">Any status</option>
          <option value="open">Open</option>
          <option value="acknowledged">Acknowledged</option>
          <option value="resolved">Resolved</option>
        </select>
      </div>

      <div className="card overflow-x-auto">
        {filtered.length === 0 ? (
          <Empty text={rows.length === 0 ? "No conflicts recorded. Generate a roster to run validation." : "No conflicts match the filters."} />
        ) : (
          <table className="w-full min-w-[980px]">
            <thead>
              <tr>
                <th className="th">Severity</th><th className="th">Type</th>
                <th className="th">Date</th><th className="th">Brand · Process</th>
                <th className="th">Employee</th><th className="th">Explanation</th>
                <th className="th">Suggested resolution</th>
                <th className="th">Status</th><th className="th text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50">
                  <td className="td"><Badge value={c.severity} /></td>
                  <td className="td text-xs font-mono">{c.conflict_type}</td>
                  <td className="td">{c.conflict_date ? fmtDate(c.conflict_date) : "—"}</td>
                  <td className="td">
                    {brands.find((b) => b.id === c.brand_id)?.brand_name || "—"}
                    {c.process_id && <> · {processes.find((p) => p.id === c.process_id)?.process_name}</>}
                  </td>
                  <td className="td">{emps.find((e) => e.id === c.employee_id)?.full_name || "—"}</td>
                  <td className="td text-xs max-w-[280px]">{c.description}</td>
                  <td className="td text-xs text-slate-500 max-w-[240px]">{c.suggested_resolution}</td>
                  <td className="td"><Badge value={c.resolution_status} /></td>
                  <td className="td text-right whitespace-nowrap">
                    <Link href={`/roster/${c.roster_id}`} className="btn-secondary !px-2 mr-1" title="Open roster">
                      <AlertTriangle className="w-3.5 h-3.5" />
                    </Link>
                    {c.resolution_status !== "resolved" && (
                      <button className="btn-secondary !px-2" title="Mark resolved" onClick={() => resolve(c)}>
                        ✓
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
