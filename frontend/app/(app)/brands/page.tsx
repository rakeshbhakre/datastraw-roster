"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Spinner, Empty, useToast, Modal } from "@/lib/ui";
import { Badge, fmtDate } from "@/lib/format";
import { Plus, Pencil } from "lucide-react";

const RULES: Record<string, string> = {
  seven_day: "7-day operations (incl. Sundays & holidays)",
  daily_except_holidays: "Daily, public holidays off",
  sundays_holidays_off: "Sundays & holidays off",
  custom: "Custom weekly schedule",
};

export default function BrandsPage() {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<any>(null);
  const [form, setForm] = useState<any>({ brand_name: "", brand_code: "", description: "", status: "active" });
  const [busy, setBusy] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const toast = useToast();

  const load = useCallback(async () => {
    try { setRows(await api<any[]>("/brands")); }
    catch (e: any) { toast.push("error", e.message); }
    finally { setLoading(false); }
  }, [toast]);
  useEffect(() => { load(); }, [load]);

  async function openDetail(b: any) {
    try { setDetail(await api<any>(`/brands/${b.id}`)); }
    catch (e: any) { toast.push("error", e.message); }
  }

  async function save() {
    setBusy(true);
    try {
      if (editing === "new") await api("/brands", { method: "POST", body: form });
      else await api(`/brands/${editing}`, { method: "PUT", body: form });
      toast.push("success", "Brand saved.");
      setEditing(null);
      await load();
    } catch (e: any) { toast.push("error", e.message); }
    finally { setBusy(false); }
  }

  if (loading) return <Spinner label="Loading brands…" />;

  const single = rows.filter((b) => b.assignment_count === 1 && b.status === "active").length;
  const active = rows.filter((b) => b.status === "active").length;

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-navy">Brands</h1>
          <p className="text-sm text-slate-500">
            {rows.length} brands · {active} active · {single} single-resource ({active ? Math.round((single / active) * 100) : 0}%)
          </p>
        </div>
        <button className="btn-primary" onClick={() => { setEditing("new"); setForm({ brand_name: "", brand_code: "", description: "", status: "active" }); }}>
          <Plus className="w-4 h-4" /> Add brand
        </button>
      </div>

      <div className="card overflow-x-auto">
        {rows.length === 0 ? (
          <Empty text="No brands yet." />
        ) : (
          <table className="w-full min-w-[800px]">
            <thead>
              <tr>
                <th className="th">Code</th><th className="th">Brand</th>
                <th className="th">Processes</th><th className="th">Employees</th>
                <th className="th">Calendar</th><th className="th">Min/day</th>
                <th className="th">Status</th><th className="th text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((b) => (
                <tr key={b.id} className="hover:bg-slate-50 cursor-pointer" onClick={() => openDetail(b)}>
                  <td className="td font-mono text-xs">{b.brand_code}</td>
                  <td className="td font-medium text-navy">{b.brand_name}</td>
                  <td className="td">{b.process_names?.join(", ") || "—"}</td>
                  <td className="td">
                    <Badge value={b.assignment_count > 1 ? "multi" : "single"} /> {b.assignment_count}
                  </td>
                  <td className="td"><Badge value={b.calendar_rule || "seven_day"} /></td>
                  <td className="td">{b.total_min_staff ?? "—"}</td>
                  <td className="td"><Badge value={b.status} /></td>
                  <td className="td text-right" onClick={(e) => e.stopPropagation()}>
                    <button className="btn-secondary !px-2" onClick={() => {
                      setEditing(b.id);
                      setForm({ brand_name: b.brand_name, brand_code: b.brand_code, description: b.description || "", status: b.status });
                    }}>
                      <Pencil className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <Modal open={!!editing} title={editing === "new" ? "Add brand" : "Edit brand"} onClose={() => setEditing(null)}>
        <div className="space-y-3">
          <div><label className="label">Brand name *</label>
            <input className="input" value={form.brand_name} onChange={(e) => setForm({ ...form, brand_name: e.target.value })} /></div>
          <div><label className="label">Brand code *</label>
            <input className="input" value={form.brand_code} onChange={(e) => setForm({ ...form, brand_code: e.target.value })} /></div>
          <div><label className="label">Description</label>
            <textarea className="input" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div><label className="label">Status</label>
            <select className="input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
              <option value="active">Active</option><option value="inactive">Inactive</option>
            </select></div>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setEditing(null)}>Cancel</button>
          <button className="btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save brand"}</button>
        </div>
      </Modal>

      {/* Brand detail */}
      <Modal open={!!detail} title={detail ? `${detail.brand.brand_name} — detail` : ""} onClose={() => setDetail(null)} width="max-w-2xl">
        {detail && (
          <div className="space-y-4 text-sm">
            <div>
              <h4 className="label">Assigned processes</h4>
              <div className="flex gap-2 flex-wrap">
                {detail.processes.length === 0 ? <span className="text-slate-400">None</span> :
                  detail.processes.map((p: any) => <Badge key={p} value={p} />)}
              </div>
            </div>
            <div>
              <h4 className="label">Assigned employees</h4>
              {detail.employees.length === 0 ? <p className="text-slate-400">None</p> : (
                <table className="w-full">
                  <thead><tr><th className="th">Employee</th><th className="th">Process</th><th className="th">Primary</th><th className="th">Priority</th></tr></thead>
                  <tbody>
                    {detail.employees.map((e: any, i: number) => (
                      <tr key={i}>
                        <td className="td">{e.employee_name}</td>
                        <td className="td">{e.process}</td>
                        <td className="td">{e.is_primary ? "Yes" : "No"}</td>
                        <td className="td">{e.priority}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
            <div>
              <h4 className="label">Operating calendars</h4>
              {detail.calendars.length === 0 ? <p className="text-slate-400">None — defaults apply</p> : (
                <ul className="space-y-1">
                  {detail.calendars.map((c: any) => (
                    <li key={c.id} className="flex items-center gap-2">
                      <Badge value={c.operating_rule} />
                      <span className="text-slate-600">{c.process ? `process: ${c.process}` : "brand default"}</span>
                      <span className="text-xs text-slate-400">from {fmtDate(c.effective_from)}</span>
                    </li>
                  ))}
                </ul>
              )}
              <p className="text-xs text-slate-400 mt-1">
                Rules: {Object.entries(RULES).map(([k, v]) => `${k} = ${v}`).join("; ")}
              </p>
            </div>
            <div>
              <h4 className="label">Coverage requirements</h4>
              {detail.coverage.length === 0 ? <p className="text-slate-400">None configured</p> : (
                <table className="w-full">
                  <thead><tr><th className="th">Process</th><th className="th">Day</th><th className="th">Date</th><th className="th">Min</th><th className="th">Max</th></tr></thead>
                  <tbody>
                    {detail.coverage.map((c: any) => (
                      <tr key={c.id}>
                        <td className="td">{c.process}</td>
                        <td className="td">{c.day_of_week != null ? ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][c.day_of_week] : "all"}</td>
                        <td className="td">{c.specific_date ? fmtDate(c.specific_date) : "—"}</td>
                        <td className="td">{c.minimum_staff}</td>
                        <td className="td">{c.maximum_staff ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
