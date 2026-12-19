"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Spinner, Empty, useToast, Modal, Confirm } from "@/lib/ui";
import { Badge, fmtDate, fmtDateTime } from "@/lib/format";
import { Plus, Check, X, CalendarClock } from "lucide-react";

type Tab = "leaves" | "availability" | "weekly" | "compoffs";

export default function LeavesPage() {
  const [tab, setTab] = useState<Tab>("leaves");
  const [leaves, setLeaves] = useState<any[]>([]);
  const [emps, setEmps] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [modal, setModal] = useState<string | null>(null);
  const [form, setForm] = useState<any>({});
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState<any>(null);
  const [filter, setFilter] = useState("");
  const toast = useToast();

  const load = useCallback(async () => {
    try {
      const [l, e] = await Promise.all([
        api<any[]>("/leaves"),
        api<any[]>("/employees?status=active"),
      ]);
      setLeaves(l); setEmps(e);
    } catch (err: any) { toast.push("error", err.message); }
    finally { setLoading(false); }
  }, [toast]);
  useEffect(() => { load(); }, [load]);

  async function act(fn: () => Promise<unknown>, ok: string) {
    setBusy(true);
    try { await fn(); toast.push("success", ok); await load(); }
    catch (e: any) { toast.push("error", e.message); }
    finally { setBusy(false); }
  }

  async function createLeave() {
    await act(() => api("/leaves", { method: "POST", body: {
      employee_id: Number(form.employee_id),
      start_date: form.start_date, end_date: form.end_date,
      leave_type: form.leave_type || "vacation",
      reason: form.reason || "",
    }}), "Leave request created.");
    setModal(null);
  }

  if (loading) return <Spinner label="Loading leaves…" />;

  const pending = leaves.filter((l) => l.status === "pending");

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-navy">Leaves & Availability</h1>
          <p className="text-sm text-slate-500">
            {pending.length} pending request(s) · approved leave blocks scheduling automatically.
          </p>
        </div>
        {tab === "leaves" && (
          <button className="btn-primary" onClick={() => {
            setModal("leave");
            setForm({ employee_id: "", start_date: "", end_date: "", leave_type: "vacation", reason: "" });
          }}>
            <Plus className="w-4 h-4" /> Request leave
          </button>
        )}
        {tab === "availability" && (
          <button className="btn-primary" onClick={() => {
            setModal("avail");
            setForm({ employee_id: "", date: "", availability_status: "unavailable", reason: "" });
          }}>
            <Plus className="w-4 h-4" /> Mark unavailable
          </button>
        )}
        {tab === "weekly" && (
          <button className="btn-primary" onClick={() => {
            setModal("weekly");
            setForm({ employee_id: "", day_of_week: 6, is_fixed: true, effective_from: "2026-01-01" });
          }}>
            <Plus className="w-4 h-4" /> Set weekly off
          </button>
        )}
      </div>

      <div className="flex gap-1 border-b border-slate-200">
        {([
          ["leaves", `Leave requests (${leaves.length})`],
          ["availability", "Availability"],
          ["weekly", "Weekly offs"],
          ["compoffs", "Comp-offs"],
        ] as const).map(([k, label]) => (
          <button key={k} onClick={() => setTab(k)}
            className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
              tab === k ? "border-accent text-accent" : "border-transparent text-slate-500 hover:text-slate-700"
            }`}>{label}</button>
        ))}
      </div>

      {tab === "leaves" && (
        <div className="card overflow-x-auto">
          {leaves.length === 0 ? <Empty text="No leave requests." /> : (
            <table className="w-full min-w-[820px]">
              <thead>
                <tr>
                  <th className="th">Employee</th><th className="th">Type</th>
                  <th className="th">Dates</th><th className="th">Reason</th>
                  <th className="th">Status</th><th className="th">Approved by</th>
                  <th className="th text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {leaves.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50">
                    <td className="td font-medium text-navy">{l.employee_name}</td>
                    <td className="td capitalize">{l.leave_type}</td>
                    <td className="td">{fmtDate(l.start_date)} → {fmtDate(l.end_date)}</td>
                    <td className="td text-xs text-slate-500 max-w-[220px] truncate">{l.reason || "—"}</td>
                    <td className="td"><Badge value={l.status} /></td>
                    <td className="td text-xs text-slate-500">{l.approved_by_name || "—"}</td>
                    <td className="td text-right whitespace-nowrap">
                      {l.status === "pending" && (
                        <>
                          <button className="btn-secondary !px-2 mr-1 text-emerald-700" disabled={busy}
                            onClick={() => act(() => api(`/leaves/${l.id}/approve`, { method: "PUT" }), "Leave approved.")}>
                            <Check className="w-3.5 h-3.5" />
                          </button>
                          <button className="btn-secondary !px-2 text-red-600" disabled={busy}
                            onClick={() => setConfirm(l)}>
                            <X className="w-3.5 h-3.5" />
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === "availability" && <AvailabilityTab toast={toast} />}
      {tab === "weekly" && <WeeklyTab toast={toast} />}
      {tab === "compoffs" && <CompOffTab toast={toast} />}

      {/* modals */}
      <Modal open={modal === "leave"} title="Request leave" onClose={() => setModal(null)}>
        <div className="space-y-3">
          <div><label className="label">Employee *</label>
            <select className="input" value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })}>
              <option value="">Select…</option>
              {emps.map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
            </select></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Start *</label>
              <input className="input" type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} /></div>
            <div><label className="label">End *</label>
              <input className="input" type="date" value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} /></div>
          </div>
          <div><label className="label">Type</label>
            <select className="input" value={form.leave_type} onChange={(e) => setForm({ ...form, leave_type: e.target.value })}>
              <option value="vacation">Vacation</option><option value="sick">Sick</option>
              <option value="personal">Personal</option><option value="unpaid">Unpaid</option>
            </select></div>
          <div><label className="label">Reason</label>
            <textarea className="input" rows={2} value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></div>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setModal(null)}>Cancel</button>
          <button className="btn-primary" onClick={createLeave} disabled={busy}>Submit request</button>
        </div>
      </Modal>

      <Modal open={modal === "avail"} title="Mark availability" onClose={() => setModal(null)}>
        <div className="space-y-3">
          <div><label className="label">Employee *</label>
            <select className="input" value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })}>
              <option value="">Select…</option>
              {emps.map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
            </select></div>
          <div><label className="label">Date *</label>
            <input className="input" type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></div>
          <div><label className="label">Status</label>
            <select className="input" value={form.availability_status} onChange={(e) => setForm({ ...form, availability_status: e.target.value })}>
              <option value="unavailable">Unavailable (blocks scheduling)</option>
              <option value="available">Available</option>
            </select></div>
          <div><label className="label">Reason</label>
            <input className="input" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></div>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setModal(null)}>Cancel</button>
          <button className="btn-primary" disabled={busy} onClick={async () => {
            await act(() => api("/availability", { method: "POST", body: {
              employee_id: Number(form.employee_id), date: form.date,
              availability_status: form.availability_status, reason: form.reason || "",
            }}), "Availability saved.");
            setModal(null);
          }}>Save</button>
        </div>
      </Modal>

      <Modal open={modal === "weekly"} title="Set weekly off" onClose={() => setModal(null)}>
        <div className="space-y-3">
          <div><label className="label">Employee *</label>
            <select className="input" value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })}>
              <option value="">Select…</option>
              {emps.map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
            </select></div>
          <div><label className="label">Day *</label>
            <select className="input" value={form.day_of_week} onChange={(e) => setForm({ ...form, day_of_week: Number(e.target.value) })}>
              {["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"].map((d, i) => (
                <option key={d} value={i}>{d}</option>
              ))}
            </select></div>
          <div><label className="label">Type</label>
            <select className="input" value={form.is_fixed} onChange={(e) => setForm({ ...form, is_fixed: e.target.value === "true" })}>
              <option value="true">Fixed (hard constraint)</option>
              <option value="false">Flexible (soft preference)</option>
            </select></div>
          <div><label className="label">Effective from</label>
            <input className="input" type="date" value={form.effective_from} onChange={(e) => setForm({ ...form, effective_from: e.target.value })} /></div>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setModal(null)}>Cancel</button>
          <button className="btn-primary" disabled={busy} onClick={async () => {
            await act(() => api("/weekly-offs", { method: "POST", body: {
              employee_id: Number(form.employee_id), day_of_week: Number(form.day_of_week),
              effective_from: form.effective_from, is_fixed: form.is_fixed,
            }}), "Weekly off saved — run impact analysis from the roster.");
            setModal(null);
          }}>Save</button>
        </div>
      </Modal>

      <Confirm
        open={!!confirm}
        title="Reject leave"
        text={`Reject ${confirm?.employee_name}'s leave request (${confirm?.start_date} → ${confirm?.end_date})?`}
        danger
        onCancel={() => setConfirm(null)}
        onConfirm={async () => {
          await act(() => api(`/leaves/${confirm.id}/reject`, { method: "PUT" }), "Leave rejected.");
          setConfirm(null);
        }}
      />
    </div>
  );
}

function AvailabilityTab({ toast }: any) {
  const [rows, setRows] = useState<any[]>([]);
  const [emps, setEmps] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    Promise.all([api<any[]>("/availability").catch(() => []), api<any[]>("/employees?status=active")])
      .then(([a, e]) => { setRows(a); setEmps(e); })
      .catch((e) => toast.push("error", e.message))
      .finally(() => setLoading(false));
  }, [toast]);
  if (loading) return <Spinner />;
  return (
    <div className="card overflow-x-auto">
      {rows.length === 0 ? <Empty text="No explicit availability records. Employees are available by default unless marked otherwise." /> : (
        <table className="w-full">
          <thead><tr><th className="th">Employee</th><th className="th">Date</th><th className="th">Status</th><th className="th">Reason</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td className="td">{emps.find((e) => e.id === r.employee_id)?.full_name || `#${r.employee_id}`}</td>
                <td className="td">{fmtDate(r.date)}</td>
                <td className="td"><Badge value={r.availability_status} /></td>
                <td className="td text-xs text-slate-500">{r.reason || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function WeeklyTab({ toast }: any) {
  const [rows, setRows] = useState<any[]>([]);
  const [emps, setEmps] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    Promise.all([api<any[]>("/weekly-offs").catch(() => []), api<any[]>("/employees?status=active")])
      .then(([w, e]) => { setRows(w); setEmps(e); })
      .catch((e) => toast.push("error", e.message))
      .finally(() => setLoading(false));
  }, [toast]);
  if (loading) return <Spinner />;
  return (
    <div className="card overflow-x-auto">
      {rows.length === 0 ? <Empty text="No weekly-off rules configured." /> : (
        <table className="w-full">
          <thead><tr><th className="th">Employee</th><th className="th">Day</th><th className="th">Type</th><th className="th">Effective</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td className="td">{emps.find((e) => e.id === r.employee_id)?.full_name || `#${r.employee_id}`}</td>
                <td className="td">{["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][r.day_of_week]}</td>
                <td className="td"><Badge value={r.is_fixed ? "fixed" : "flexible"} /></td>
                <td className="td text-xs text-slate-500">{fmtDate(r.effective_from)}{r.effective_until ? ` → ${fmtDate(r.effective_until)}` : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function CompOffTab({ toast }: any) {
  const [rows, setRows] = useState<any[]>([]);
  const [emps, setEmps] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [modal, setModal] = useState(false);
  const [form, setForm] = useState<any>({ employee_id: "", earned_date: "", available_date: "", expiry_date: "" });

  const load = useCallback(() => {
    Promise.all([api<any[]>("/comp-offs").catch(() => []), api<any[]>("/employees?status=active")])
      .then(([c, e]) => { setRows(c); setEmps(e); })
      .catch((e) => toast.push("error", e.message))
      .finally(() => setLoading(false));
  }, [toast]);
  useEffect(() => { load(); }, [load]);

  if (loading) return <Spinner />;
  return (
    <div className="space-y-3">
      <button className="btn-primary" onClick={() => setModal(true)}><Plus className="w-4 h-4" /> Grant comp-off</button>
      <div className="card overflow-x-auto">
        {rows.length === 0 ? <Empty text="No comp-offs recorded." /> : (
          <table className="w-full min-w-[700px]">
            <thead><tr><th className="th">Employee</th><th className="th">Earned</th><th className="th">Available</th><th className="th">Expires</th><th className="th">Status</th><th className="th text-right">Actions</th></tr></thead>
            <tbody>
              {rows.map((c) => (
                <tr key={c.id}>
                  <td className="td">{emps.find((e) => e.id === c.employee_id)?.full_name || `#${c.employee_id}`}</td>
                  <td className="td">{fmtDate(c.earned_date)}</td>
                  <td className="td">{fmtDate(c.available_date)}</td>
                  <td className="td">{fmtDate(c.expiry_date)}</td>
                  <td className="td"><Badge value={c.status} /></td>
                  <td className="td text-right">
                    {c.status === "available" && (
                      <button className="btn-secondary" disabled={busy} onClick={async () => {
                        setBusy(true);
                        try {
                          await api(`/comp-offs/${c.id}/consume`, { method: "POST" });
                          toast.push("success", "Comp-off consumed — an approved leave was created.");
                          load();
                        } catch (e: any) { toast.push("error", e.message); }
                        finally { setBusy(false); }
                      }}>
                        <CalendarClock className="w-3.5 h-3.5" /> Consume
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      <Modal open={modal} title="Grant comp-off" onClose={() => setModal(false)}>
        <div className="space-y-3">
          <div><label className="label">Employee *</label>
            <select className="input" value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })}>
              <option value="">Select…</option>
              {emps.map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
            </select></div>
          <div className="grid grid-cols-3 gap-2">
            <div><label className="label">Earned *</label>
              <input className="input" type="date" value={form.earned_date} onChange={(e) => setForm({ ...form, earned_date: e.target.value })} /></div>
            <div><label className="label">Available *</label>
              <input className="input" type="date" value={form.available_date} onChange={(e) => setForm({ ...form, available_date: e.target.value })} /></div>
            <div><label className="label">Expires</label>
              <input className="input" type="date" value={form.expiry_date} onChange={(e) => setForm({ ...form, expiry_date: e.target.value })} /></div>
          </div>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setModal(false)}>Cancel</button>
          <button className="btn-primary" disabled={busy} onClick={async () => {
            setBusy(true);
            try {
              await api("/comp-offs", { method: "POST", body: {
                employee_id: Number(form.employee_id), earned_date: form.earned_date,
                available_date: form.available_date,
                ...(form.expiry_date ? { expiry_date: form.expiry_date } : {}),
              }});
              toast.push("success", "Comp-off granted.");
              setModal(false);
              load();
            } catch (e: any) { toast.push("error", e.message); }
            finally { setBusy(false); }
          }}>Grant</button>
        </div>
      </Modal>
    </div>
  );
}
