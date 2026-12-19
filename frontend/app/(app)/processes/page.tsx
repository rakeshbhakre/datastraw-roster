"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Spinner, Empty, useToast, Modal } from "@/lib/ui";
import { Badge, fmtDate } from "@/lib/format";
import { Plus, Pencil } from "lucide-react";

export default function ProcessesPage() {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<any>(null);
  const [form, setForm] = useState<any>({ process_name: "", process_code: "", description: "", status: "active" });
  const [busy, setBusy] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const toast = useToast();

  const load = useCallback(async () => {
    try { setRows(await api<any[]>("/processes")); }
    catch (e: any) { toast.push("error", e.message); }
    finally { setLoading(false); }
  }, [toast]);
  useEffect(() => { load(); }, [load]);

  async function openDetail(p: any) {
    try { setDetail(await api<any>(`/processes/${p.id}`)); }
    catch (e: any) { toast.push("error", e.message); }
  }

  async function save() {
    setBusy(true);
    try {
      if (editing === "new") await api("/processes", { method: "POST", body: form });
      else await api(`/processes/${editing}`, { method: "PUT", body: form });
      toast.push("success", "Process saved.");
      setEditing(null);
      await load();
    } catch (e: any) { toast.push("error", e.message); }
    finally { setBusy(false); }
  }

  if (loading) return <Spinner label="Loading processes…" />;

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-navy">Processes</h1>
          <p className="text-sm text-slate-500">
            Configurable business processes (CS, ACC, Retention, NDR, QA, Sales Ops in the demo set).
          </p>
        </div>
        <button className="btn-primary" onClick={() => { setEditing("new"); setForm({ process_name: "", process_code: "", description: "", status: "active" }); }}>
          <Plus className="w-4 h-4" /> Add process
        </button>
      </div>

      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
        {rows.length === 0 && <div className="card"><Empty text="No processes yet." /></div>}
        {rows.map((p) => (
          <div key={p.id} className="card p-4 cursor-pointer hover:shadow-md" onClick={() => openDetail(p)}>
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs font-mono text-slate-400">{p.process_code}</p>
                <h2 className="font-semibold text-navy">{p.process_name}</h2>
              </div>
              <Badge value={p.status} />
            </div>
            <p className="text-xs text-slate-500 mt-2 line-clamp-2">{p.description || "No description"}</p>
            <div className="flex gap-3 mt-3 text-xs text-slate-500">
              <span>{p.brand_count} brands</span>
              <span>{p.assigned_employee_count} employees</span>
            </div>
            <div className="mt-3" onClick={(e) => e.stopPropagation()}>
              <button className="btn-secondary" onClick={() => {
                setEditing(p.id);
                setForm({ process_name: p.process_name, process_code: p.process_code, description: p.description || "", status: p.status });
              }}>
                <Pencil className="w-3.5 h-3.5" /> Edit
              </button>
            </div>
          </div>
        ))}
      </div>

      <Modal open={!!editing} title={editing === "new" ? "Add process" : "Edit process"} onClose={() => setEditing(null)}>
        <div className="space-y-3">
          <div><label className="label">Process name *</label>
            <input className="input" value={form.process_name} onChange={(e) => setForm({ ...form, process_name: e.target.value })} /></div>
          <div><label className="label">Process code *</label>
            <input className="input" value={form.process_code} onChange={(e) => setForm({ ...form, process_code: e.target.value })} /></div>
          <div><label className="label">Description</label>
            <textarea className="input" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div><label className="label">Status</label>
            <select className="input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
              <option value="active">Active</option><option value="inactive">Inactive</option>
            </select></div>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setEditing(null)}>Cancel</button>
          <button className="btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save process"}</button>
        </div>
      </Modal>

      <Modal open={!!detail} title={detail ? `${detail.process.process_name} — detail` : ""} onClose={() => setDetail(null)} width="max-w-2xl">
        {detail && (
          <div className="space-y-4 text-sm">
            <div>
              <h4 className="label">Brands using this process</h4>
              {detail.brands.length === 0 ? <p className="text-slate-400">None</p> : (
                <ul className="flex flex-wrap gap-2">
                  {detail.brands.map((b: any) => (
                    <li key={b.brand} className="px-2 py-1 bg-slate-100 rounded text-slate-600 text-xs">{b.brand}</li>
                  ))}
                </ul>
              )}
            </div>
            <div>
              <h4 className="label">Assigned employees</h4>
              {detail.employees.length === 0 ? <p className="text-slate-400">None</p> : (
                <table className="w-full">
                  <thead><tr><th className="th">Employee</th><th className="th">Brand</th><th className="th">Primary</th></tr></thead>
                  <tbody>
                    {detail.employees.map((e: any, i: number) => (
                      <tr key={i}><td className="td">{e.employee_name}</td><td className="td">{e.brand}</td><td className="td">{e.is_primary ? "Yes" : "No"}</td></tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
            <div>
              <h4 className="label">Coverage on this process</h4>
              {detail.coverage.length === 0 ? <p className="text-slate-400">None</p> : (
                <ul className="space-y-1 text-slate-600">
                  {detail.coverage.map((c: any) => (
                    <li key={c.id}>
                      {c.brand} — min {c.minimum_staff}/day
                      {c.day_of_week != null && <> on {["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][c.day_of_week]}</>}
                      {c.specific_date && <> on {fmtDate(c.specific_date)}</>}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
