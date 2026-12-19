"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Spinner, Empty, useToast, Modal } from "@/lib/ui";
import { Badge } from "@/lib/format";
import { Plus, Pencil, Users } from "lucide-react";

export default function PodsPage() {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<any>(null);
  const [form, setForm] = useState<any>({ pod_name: "", pod_lead_employee_id: "", description: "", status: "active" });
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  const load = useCallback(async () => {
    try { setRows(await api<any[]>("/pods")); }
    catch (e: any) { toast.push("error", e.message); }
    finally { setLoading(false); }
  }, [toast]);
  useEffect(() => { load(); }, [load]);

  async function save() {
    setBusy(true);
    try {
      const body: any = { ...form };
      if (!body.pod_lead_employee_id) delete body.pod_lead_employee_id;
      else body.pod_lead_employee_id = Number(body.pod_lead_employee_id);
      if (editing === "new") await api("/pods", { method: "POST", body });
      else await api(`/pods/${editing}`, { method: "PUT", body });
      toast.push("success", "Pod saved.");
      setEditing(null);
      await load();
    } catch (e: any) { toast.push("error", e.message); }
    finally { setBusy(false); }
  }

  if (loading) return <Spinner label="Loading pods…" />;

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-navy">Pods</h1>
          <p className="text-sm text-slate-500">Operational units with a designated lead and member roster.</p>
        </div>
        <button className="btn-primary" onClick={() => { setEditing("new"); setForm({ pod_name: "", pod_lead_employee_id: "", description: "", status: "active" }); }}>
          <Plus className="w-4 h-4" /> Add pod
        </button>
      </div>

      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
        {rows.length === 0 && <div className="card"><Empty text="No pods yet." /></div>}
        {rows.map((p) => (
          <div key={p.id} className="card p-4">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="font-semibold text-navy">{p.pod_name}</h2>
                <p className="text-xs text-slate-400">{p.description || "No description"}</p>
              </div>
              <Badge value={p.status} />
            </div>
            <div className="mt-3 text-sm space-y-1.5">
              <p className="text-slate-600">
                Lead: <b>{p.lead_name || "—"}</b>
              </p>
              <p className="text-slate-600">{p.employee_count} members</p>
              {p.member_names?.length > 0 && (
                <p className="text-xs text-slate-400 line-clamp-2">{p.member_names.slice(0, 6).join(", ")}{p.member_names.length > 6 ? "…" : ""}</p>
              )}
            </div>
            <div className="flex gap-2 mt-3">
              <button className="btn-secondary" onClick={() => {
                setEditing(p.id);
                setForm({ pod_name: p.pod_name, pod_lead_employee_id: p.pod_lead_employee_id || "", description: p.description || "", status: p.status });
              }}>
                <Pencil className="w-3.5 h-3.5" /> Edit
              </button>
              <Link href={`/roster`} className="btn-secondary">
                <Users className="w-3.5 h-3.5" /> Rosters
              </Link>
            </div>
          </div>
        ))}
      </div>

      <Modal open={!!editing} title={editing === "new" ? "Add pod" : "Edit pod"} onClose={() => setEditing(null)}>
        <div className="space-y-3">
          <div><label className="label">Pod name *</label>
            <input className="input" value={form.pod_name} onChange={(e) => setForm({ ...form, pod_name: e.target.value })} /></div>
          <div><label className="label">Pod lead</label>
            <input className="input" placeholder="Select an employee in Resource Allocation" value={form.pod_lead_employee_id} onChange={(e) => setForm({ ...form, pod_lead_employee_id: e.target.value })} />
            <p className="text-xs text-slate-400 mt-1">Enter the employee ID (see Employees page), or leave blank.</p>
          </div>
          <div><label className="label">Description</label>
            <textarea className="input" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div><label className="label">Status</label>
            <select className="input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
              <option value="active">Active</option><option value="inactive">Inactive</option>
            </select></div>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setEditing(null)}>Cancel</button>
          <button className="btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save pod"}</button>
        </div>
      </Modal>
    </div>
  );
}
