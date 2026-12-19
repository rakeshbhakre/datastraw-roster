"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Spinner, Empty, useToast, Modal, Confirm } from "@/lib/ui";
import { Badge, fmtDate } from "@/lib/format";
import { Plus, Trash2, ArrowLeftRight } from "lucide-react";

export default function AllocationPage() {
  const [rows, setRows] = useState<any[]>([]);
  const [employees, setEmployees] = useState<any[]>([]);
  const [brands, setBrands] = useState<any[]>([]);
  const [processes, setProcesses] = useState<any[]>([]);
  const [pods, setPods] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState("");
  const [fBrand, setFBrand] = useState("");
  const [fProcess, setFProcess] = useState("");
  const [fPod, setFPod] = useState("");
  const [modal, setModal] = useState<any>(null);
  const [form, setForm] = useState<any>({});
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState<any>(null);
  const toast = useToast();

  const load = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (q) params.set("search", q);
      if (fBrand) params.set("brand_id", fBrand);
      if (fProcess) params.set("process_id", fProcess);
      if (fPod) params.set("pod_id", fPod);
      const [a, e, b, p, pl] = await Promise.all([
        api<any[]>(`/assignments?${params}`),
        api<any[]>("/employees?status=active"),
        api<any[]>("/brands?status=active"),
        api<any[]>("/processes?status=active"),
        api<any[]>("/pods"),
      ]);
      setRows(a); setEmployees(e); setBrands(b); setProcesses(p); setPods(pl);
    } catch (err: any) { toast.push("error", err.message); }
    finally { setLoading(false); }
  }, [q, fBrand, fProcess, fPod, toast]);

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  function openNew() {
    setModal("new");
    setForm({
      employee_id: "", brand_id: "", process_id: "", allocation_percentage: 100,
      priority: 1, is_primary: true, effective_from: "2026-01-01", effective_until: "",
    });
  }

  function openEdit(a: any) {
    setModal(a.id);
    setForm({
      employee_id: a.employee_id, brand_id: a.brand_id, process_id: a.process_id,
      allocation_percentage: a.allocation_percentage, priority: a.priority,
      is_primary: a.is_primary, effective_from: a.effective_from?.slice(0, 10) || "",
      effective_until: a.effective_until?.slice(0, 10) || "",
    });
  }

  async function save() {
    setBusy(true);
    try {
      const body: any = {
        employee_id: Number(form.employee_id),
        brand_id: Number(form.brand_id),
        process_id: Number(form.process_id),
        allocation_percentage: Number(form.allocation_percentage),
        priority: Number(form.priority),
        is_primary: !!form.is_primary,
        effective_from: form.effective_from,
        ...(form.effective_until ? { effective_until: form.effective_until } : {}),
      };
      if (modal === "new") await api("/assignments", { method: "POST", body });
      else await api(`/assignments/${modal}`, { method: "PUT", body });
      toast.push("success", "Assignment saved.");
      setModal(null);
      await load();
    } catch (e: any) { toast.push("error", e.message); }
    finally { setBusy(false); }
  }

  async function remove(a: any) {
    try {
      await api(`/assignments/${a.id}`, { method: "DELETE" });
      toast.push("success", "Assignment removed.");
      setConfirm(null);
      await load();
    } catch (e: any) { toast.push("error", e.message); }
  }

  if (loading && rows.length === 0) return <Spinner label="Loading allocations…" />;

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-navy">Resource Allocation</h1>
          <p className="text-sm text-slate-500">
            Employee ↔ brand ↔ process relationships with priority, allocation % and effective dates.
          </p>
        </div>
        <button className="btn-primary" onClick={openNew}>
          <Plus className="w-4 h-4" /> Assign resource
        </button>
      </div>

      <div className="flex gap-2 flex-wrap">
        <input className="input !w-56" placeholder="Search employee…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="input !w-44" value={fBrand} onChange={(e) => setFBrand(e.target.value)}>
          <option value="">All brands</option>
          {brands.map((b) => <option key={b.id} value={b.id}>{b.brand_name}</option>)}
        </select>
        <select className="input !w-44" value={fProcess} onChange={(e) => setFProcess(e.target.value)}>
          <option value="">All processes</option>
          {processes.map((p) => <option key={p.id} value={p.id}>{p.process_name}</option>)}
        </select>
        <select className="input !w-40" value={fPod} onChange={(e) => setFPod(e.target.value)}>
          <option value="">All pods</option>
          {pods.map((p) => <option key={p.id} value={p.id}>{p.pod_name}</option>)}
        </select>
      </div>

      <div className="card overflow-x-auto">
        {rows.length === 0 ? (
          <Empty text="No assignments match the filters." action={<button className="btn-primary" onClick={openNew}>Assign resource</button>} />
        ) : (
          <table className="w-full min-w-[900px]">
            <thead>
              <tr>
                <th className="th">Employee</th><th className="th">Pod</th>
                <th className="th">Brand</th><th className="th">Process</th>
                <th className="th">Type</th><th className="th">Alloc %</th>
                <th className="th">Priority</th><th className="th">Effective</th>
                <th className="th">Status</th><th className="th text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((a) => (
                <tr key={a.id} className="hover:bg-slate-50">
                  <td className="td font-medium text-navy">{a.employee_name}</td>
                  <td className="td text-slate-500">{a.pod_name || "—"}</td>
                  <td className="td">{a.brand_name}</td>
                  <td className="td">{a.process_name}</td>
                  <td className="td"><Badge value={a.is_primary ? "primary" : "backup"} /></td>
                  <td className="td">{a.allocation_percentage}%</td>
                  <td className="td">{a.priority}</td>
                  <td className="td text-xs text-slate-500">
                    {fmtDate(a.effective_from)}{a.effective_until ? ` → ${fmtDate(a.effective_until)}` : " → open"}
                  </td>
                  <td className="td"><Badge value={a.status} /></td>
                  <td className="td text-right whitespace-nowrap">
                    <button className="btn-secondary !px-2 mr-1" onClick={() => openEdit(a)} title="Edit">
                      <ArrowLeftRight className="w-3.5 h-3.5" />
                    </button>
                    <button className="btn-secondary !px-2" onClick={() => setConfirm(a)} title="Remove">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <Modal open={!!modal} title={modal === "new" ? "Assign resource" : "Edit assignment"} onClose={() => setModal(null)}>
        <div className="grid grid-cols-2 gap-3">
          <div className="col-span-2"><label className="label">Employee *</label>
            <select className="input" value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })}>
              <option value="">Select…</option>
              {employees.map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>)}
            </select></div>
          <div><label className="label">Brand *</label>
            <select className="input" value={form.brand_id} onChange={(e) => setForm({ ...form, brand_id: e.target.value })}>
              <option value="">Select…</option>
              {brands.map((b) => <option key={b.id} value={b.id}>{b.brand_name}</option>)}
            </select></div>
          <div><label className="label">Process *</label>
            <select className="input" value={form.process_id} onChange={(e) => setForm({ ...form, process_id: e.target.value })}>
              <option value="">Select…</option>
              {processes.map((p) => <option key={p.id} value={p.id}>{p.process_name}</option>)}
            </select></div>
          <div><label className="label">Allocation %</label>
            <input className="input" type="number" min={1} max={100} value={form.allocation_percentage} onChange={(e) => setForm({ ...form, allocation_percentage: e.target.value })} /></div>
          <div><label className="label">Priority</label>
            <input className="input" type="number" min={1} max={9} value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })} /></div>
          <div><label className="label">Effective from</label>
            <input className="input" type="date" value={form.effective_from} onChange={(e) => setForm({ ...form, effective_from: e.target.value })} /></div>
          <div><label className="label">Effective until</label>
            <input className="input" type="date" value={form.effective_until} onChange={(e) => setForm({ ...form, effective_until: e.target.value })} /></div>
          <label className="col-span-2 flex items-center gap-2 text-sm text-slate-600">
            <input type="checkbox" checked={!!form.is_primary} onChange={(e) => setForm({ ...form, is_primary: e.target.checked })} />
            Primary assignment (uncheck for backup pool membership)
          </label>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setModal(null)}>Cancel</button>
          <button className="btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save assignment"}</button>
        </div>
      </Modal>

      <Confirm
        open={!!confirm}
        title="Remove assignment"
        text={`${confirm?.employee_name} will no longer be eligible for ${confirm?.brand_name} · ${confirm?.process_name}. Existing roster rows are unaffected until regeneration.`}
        danger
        onConfirm={() => remove(confirm)}
        onCancel={() => setConfirm(null)}
      />
    </div>
  );
}
