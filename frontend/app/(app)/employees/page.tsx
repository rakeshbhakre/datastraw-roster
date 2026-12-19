"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Spinner, Empty, useToast, Modal, Confirm } from "@/lib/ui";
import { Badge } from "@/lib/format";
import { Plus, Search, Pencil, Archive, RotateCcw } from "lucide-react";

const EMPTY = {
  employee_code: "", full_name: "", email: "", phone: "", pod_id: "",
  max_daily_workload: 2, max_weekly_workload: 6, preferred_weekly_off: "",
  joining_date: "",
};

export default function EmployeesPage() {
  const [rows, setRows] = useState<any[]>([]);
  const [pods, setPods] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState("");
  const [fStatus, setFStatus] = useState("active");
  const [fPod, setFPod] = useState("");
  const [editing, setEditing] = useState<any>(null);
  const [form, setForm] = useState<any>(EMPTY);
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState<any>(null);
  const toast = useToast();

  const load = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (q) params.set("search", q);
      if (fStatus) params.set("status", fStatus);
      if (fPod) params.set("pod_id", fPod);
      const [e, p] = await Promise.all([
        api<any[]>(`/employees?${params}`),
        api<any[]>("/pods"),
      ]);
      setRows(e); setPods(p);
    } catch (err: any) { toast.push("error", err.message); }
    finally { setLoading(false); }
  }, [q, fStatus, fPod, toast]);

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  function openNew() {
    setEditing("new");
    setForm(EMPTY);
  }

  function openEdit(e: any) {
    setEditing(e.id);
    setForm({
      employee_code: e.employee_code, full_name: e.full_name, email: e.email,
      phone: e.phone || "", pod_id: e.pod_id || "",
      max_daily_workload: e.max_daily_workload, max_weekly_workload: e.max_weekly_workload,
      preferred_weekly_off: e.preferred_weekly_off ?? "",
      joining_date: e.joining_date || "",
    });
  }

  async function save() {
    setBusy(true);
    try {
      const body: any = { ...form };
      body.pod_id = body.pod_id ? Number(body.pod_id) : null;
      if (!body.joining_date) delete body.joining_date;
      if (body.preferred_weekly_off === "") body.preferred_weekly_off = null;
      body.max_daily_workload = Number(body.max_daily_workload);
      body.max_weekly_workload = Number(body.max_weekly_workload);
      if (editing === "new") await api("/employees", { method: "POST", body });
      else await api(`/employees/${editing}`, { method: "PUT", body });
      toast.push("success", editing === "new" ? "Employee created." : "Employee updated.");
      setEditing(null);
      await load();
    } catch (e: any) { toast.push("error", e.message); }
    finally { setBusy(false); }
  }

  async function archive(e: any) {
    try {
      await api(`/employees/${e.id}`, { method: "DELETE" });
      toast.push("success", `${e.full_name} archived.`);
      setConfirm(null);
      await load();
    } catch (err: any) { toast.push("error", err.message); }
  }

  async function restore(e: any) {
    try {
      await api(`/employees/${e.id}`, { method: "PUT", body: { employment_status: "active" } });
      toast.push("success", `${e.full_name} restored.`);
      await load();
    } catch (err: any) { toast.push("error", err.message); }
  }

  if (loading && rows.length === 0) return <Spinner label="Loading employees…" />;

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-navy">Employees</h1>
          <p className="text-sm text-slate-500">{rows.length} shown · 36+ in the demo dataset</p>
        </div>
        <button className="btn-primary" onClick={openNew}>
          <Plus className="w-4 h-4" /> Add employee
        </button>
      </div>

      <div className="flex gap-2 flex-wrap">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 absolute left-2.5 top-2 text-slate-400" />
          <input
            className="input !pl-8"
            placeholder="Search by name, code or email…"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
        <select className="input !w-40" value={fStatus} onChange={(e) => setFStatus(e.target.value)}>
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="inactive">Inactive</option>
          <option value="archived">Archived</option>
        </select>
        <select className="input !w-44" value={fPod} onChange={(e) => setFPod(e.target.value)}>
          <option value="">All pods</option>
          {pods.map((p) => <option key={p.id} value={p.id}>{p.pod_name}</option>)}
        </select>
      </div>

      <div className="card overflow-x-auto">
        {rows.length === 0 ? (
          <Empty text="No employees match the current filters." />
        ) : (
          <table className="w-full min-w-[900px]">
            <thead>
              <tr>
                <th className="th">Code</th><th className="th">Name</th>
                <th className="th">Email</th><th className="th">Pod</th>
                <th className="th">Daily / Weekly cap</th><th className="th">Preferred off</th>
                <th className="th">Status</th><th className="th text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((e) => (
                <tr key={e.id} className="hover:bg-slate-50">
                  <td className="td font-mono text-xs">{e.employee_code}</td>
                  <td className="td font-medium text-navy">{e.full_name}</td>
                  <td className="td text-slate-500">{e.email}</td>
                  <td className="td">{pods.find((p) => p.id === e.pod_id)?.pod_name || "—"}</td>
                  <td className="td">{e.max_daily_workload} / {e.max_weekly_workload}</td>
                  <td className="td">{e.preferred_weekly_off != null ? ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][e.preferred_weekly_off] : "—"}</td>
                  <td className="td"><Badge value={e.employment_status} /></td>
                  <td className="td text-right whitespace-nowrap">
                    <button className="btn-secondary !px-2 mr-1" onClick={() => openEdit(e)} title="Edit">
                      <Pencil className="w-3.5 h-3.5" />
                    </button>
                    {e.employment_status === "archived" ? (
                      <button className="btn-secondary !px-2" onClick={() => restore(e)} title="Restore">
                        <RotateCcw className="w-3.5 h-3.5" />
                      </button>
                    ) : (
                      <button className="btn-secondary !px-2" onClick={() => setConfirm(e)} title="Archive">
                        <Archive className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <Modal
        open={!!editing}
        title={editing === "new" ? "Add employee" : "Edit employee"}
        onClose={() => setEditing(null)}
      >
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">Employee code *</label>
            <input className="input" value={form.employee_code} onChange={(e) => setForm({ ...form, employee_code: e.target.value })} /></div>
          <div><label className="label">Full name *</label>
            <input className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></div>
          <div><label className="label">Email *</label>
            <input className="input" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
          <div><label className="label">Phone</label>
            <input className="input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
          <div><label className="label">Pod</label>
            <select className="input" value={form.pod_id} onChange={(e) => setForm({ ...form, pod_id: e.target.value })}>
              <option value="">— None —</option>
              {pods.map((p) => <option key={p.id} value={p.id}>{p.pod_name}</option>)}
            </select></div>
          <div><label className="label">Joining date</label>
            <input className="input" type="date" value={form.joining_date} onChange={(e) => setForm({ ...form, joining_date: e.target.value })} /></div>
          <div><label className="label">Max daily workload</label>
            <input className="input" type="number" min={1} max={4} value={form.max_daily_workload} onChange={(e) => setForm({ ...form, max_daily_workload: e.target.value })} /></div>
          <div><label className="label">Max weekly workload</label>
            <input className="input" type="number" min={1} max={7} value={form.max_weekly_workload} onChange={(e) => setForm({ ...form, max_weekly_workload: e.target.value })} /></div>
          <div><label className="label">Preferred weekly off</label>
            <select className="input" value={form.preferred_weekly_off} onChange={(e) => setForm({ ...form, preferred_weekly_off: e.target.value })}>
              <option value="">— None —</option>
              {["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"].map((d, i) => (
                <option key={d} value={i}>{d}</option>
              ))}
            </select></div>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setEditing(null)}>Cancel</button>
          <button className="btn-primary" onClick={save} disabled={busy}>
            {busy ? "Saving…" : "Save employee"}
          </button>
        </div>
      </Modal>

      <Confirm
        open={!!confirm}
        title="Archive employee"
        text={`${confirm?.full_name} will be archived. Archived employees cannot be scheduled for new assignments. Existing roster history is preserved.`}
        danger
        onConfirm={() => archive(confirm)}
        onCancel={() => setConfirm(null)}
      />
    </div>
  );
}
