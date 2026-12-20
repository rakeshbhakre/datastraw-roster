"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Spinner, Empty, useToast, Modal, Confirm } from "@/lib/ui";
import { fmtDate } from "@/lib/format";
import { Plus, Trash2, Pencil, ShieldCheck } from "lucide-react";

const DOW = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export default function CoveragePage() {
  const [rows, setRows] = useState<any[]>([]);
  const [brands, setBrands] = useState<any[]>([]);
  const [processes, setProcesses] = useState<any[]>([]);
  const [calendars, setCalendars] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<"coverage" | "calendars">("coverage");
  const [modal, setModal] = useState<string | null>(null);
  const [form, setForm] = useState<any>({});
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState<any>(null);
  const [fBrand, setFBrand] = useState("");
  const toast = useToast();

  const load = useCallback(async () => {
    try {
      const [c, b, p, cal] = await Promise.all([
        api<any[]>("/coverage"),
        api<any[]>("/brands"),
        api<any[]>("/processes"),
        api<any[]>("/calendars").catch(() => []),
      ]);
      setRows(c); setBrands(b); setProcesses(p); setCalendars(cal);
    } catch (e: any) { toast.push("error", e.message); }
    finally { setLoading(false); }
  }, [toast]);
  useEffect(() => { load(); }, [load]);

  const filtered = rows.filter((c) => !fBrand || c.brand_id === Number(fBrand));

  async function save() {
    setBusy(true);
    try {
      const body: any = {
        brand_id: Number(form.brand_id),
        process_id: Number(form.process_id),
        minimum_staff: Number(form.minimum_staff),
        effective_from: form.effective_from,
        ...(form.maximum_staff ? { maximum_staff: Number(form.maximum_staff) } : {}),
        ...(form.day_of_week !== "" ? { day_of_week: Number(form.day_of_week) } : {}),
        ...(form.specific_date ? { specific_date: form.specific_date } : {}),
        ...(form.effective_until ? { effective_until: form.effective_until } : {}),
      };
      if (modal === "new") await api("/coverage", { method: "POST", body });
      else await api(`/coverage/${modal}`, { method: "PUT", body });
      toast.push("success", "Coverage requirement saved.");
      setModal(null);
      await load();
    } catch (e: any) { toast.push("error", e.message); }
    finally { setBusy(false); }
  }

  async function saveCalendar() {
    setBusy(true);
    try {
      const body: any = {
        brand_id: Number(form.brand_id),
        calendar_name: form.calendar_name || "calendar",
        operating_rule: form.operating_rule,
        effective_from: form.effective_from,
        ...(form.process_id ? { process_id: Number(form.process_id) } : {}),
        ...(form.operating_rule === "custom" ? {
          custom_off_weekdays: (form.custom_off || "").split(",").map((x: string) => Number(x.trim())).filter((n: number) => !isNaN(n)),
        } : {}),
      };
      if (modal === "new-cal") await api("/calendars", { method: "POST", body });
      else await api(`/calendars/${String(modal).replace("edit-cal-", "")}`, { method: "PUT", body });
      toast.push("success", "Calendar saved.");
      setModal(null);
      await load();
    } catch (e: any) { toast.push("error", e.message); }
    finally { setBusy(false); }
  }

  if (loading) return <Spinner label="Loading coverage…" />;

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-navy">Coverage & Calendars</h1>
          <p className="text-sm text-slate-500">
            Minimum staffing per brand × process (optionally per weekday or date), and operating calendars.
          </p>
        </div>
        <div className="flex gap-2">
          <button className="btn-secondary" onClick={() => {
            setModal("new-cal");
            setForm({ brand_id: "", process_id: "", calendar_name: "", operating_rule: "seven_day", effective_from: "2026-01-01", custom_off: "" });
          }}>Add calendar</button>
          <button className="btn-primary" onClick={() => {
            setModal("new");
            setForm({ brand_id: "", process_id: "", minimum_staff: 1, maximum_staff: "", day_of_week: "", specific_date: "", effective_from: "2026-01-01", effective_until: "" });
          }}>
            <Plus className="w-4 h-4" /> Add coverage rule
          </button>
        </div>
      </div>

      <div className="flex gap-1 border-b border-slate-200">
        {([["coverage", "Coverage requirements"], ["calendars", `Operating calendars (${calendars.length})`]] as const).map(([k, label]) => (
          <button key={k} onClick={() => setTab(k as any)}
            className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
              tab === k ? "border-accent text-accent" : "border-transparent text-slate-500 hover:text-slate-700"
            }`}>{label}</button>
        ))}
        <div className="ml-auto py-1.5">
          <select className="input !w-44 !py-1" value={fBrand} onChange={(e) => setFBrand(e.target.value)}>
            <option value="">All brands</option>
            {brands.map((b) => <option key={b.id} value={b.id}>{b.brand_name}</option>)}
          </select>
        </div>
      </div>

      {tab === "coverage" ? (
        <div className="card overflow-x-auto">
          {filtered.length === 0 ? <Empty text="No coverage requirements." /> : (
            <table className="w-full min-w-[860px]">
              <thead>
                <tr>
                  <th className="th">Brand</th><th className="th">Process</th>
                  <th className="th">Applies to</th><th className="th">Min</th><th className="th">Max</th>
                  <th className="th">Effective</th><th className="th">Status</th>
                  <th className="th text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50">
                    <td className="td font-medium text-navy">{c.brand_name}</td>
                    <td className="td">{c.process_name}</td>
                    <td className="td">
                      {c.specific_date ? `Date: ${fmtDate(c.specific_date)}`
                        : c.day_of_week != null ? DOW[c.day_of_week]
                        : "Every operating day"}
                    </td>
                    <td className="td font-semibold">{c.minimum_staff}</td>
                    <td className="td">{c.maximum_staff ?? "—"}</td>
                    <td className="td text-xs text-slate-500">
                      {fmtDate(c.effective_from)}{c.effective_until ? ` → ${fmtDate(c.effective_until)}` : ""}
                    </td>
                    <td className="td text-xs">{c.status}</td>
                    <td className="td text-right whitespace-nowrap">
                      <button className="btn-secondary !px-2 mr-1" onClick={() => {
                        setModal(c.id);
                        setForm({
                          brand_id: c.brand_id, process_id: c.process_id,
                          minimum_staff: c.minimum_staff, maximum_staff: c.maximum_staff || "",
                          day_of_week: c.day_of_week ?? "", specific_date: c.specific_date || "",
                          effective_from: c.effective_from?.slice(0, 10),
                          effective_until: c.effective_until?.slice(0, 10) || "",
                        });
                      }}><Pencil className="w-3.5 h-3.5" /></button>
                      <button className="btn-secondary !px-2" onClick={() => setConfirm(c)}>
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      ) : (
        <div className="card overflow-x-auto">
          {calendars.length === 0 ? <Empty text="No calendars configured." /> : (
            <table className="w-full min-w-[760px]">
              <thead>
                <tr>
                  <th className="th">Brand</th><th className="th">Scope</th><th className="th">Name</th>
                  <th className="th">Rule</th><th className="th">Custom off days</th>
                  <th className="th">Effective</th><th className="th text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {calendars.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50">
                    <td className="td font-medium text-navy">{c.brand_name}</td>
                    <td className="td">{c.process ? `Process: ${c.process}` : "Brand default"}</td>
                    <td className="td">{c.calendar_name}</td>
                    <td className="td capitalize">{String(c.operating_rule).replace(/_/g, " ")}</td>
                    <td className="td text-xs">{c.custom_off_weekdays?.join(", ") || "—"}</td>
                    <td className="td text-xs text-slate-500">{fmtDate(c.effective_from)}</td>
                    <td className="td text-right">
                      <button className="btn-secondary !px-2" onClick={() => {
                        setModal(`edit-cal-${c.id}`);
                        setForm({
                          brand_id: c.brand_id, process_id: c.process_id || "",
                          calendar_name: c.calendar_name, operating_rule: c.operating_rule,
                          effective_from: c.effective_from?.slice(0, 10),
                          custom_off: (c.custom_off_weekdays || []).join(", "),
                        });
                      }}><Pencil className="w-3.5 h-3.5" /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* Coverage modal */}
      <Modal
        open={modal === "new" || (modal !== null && modal !== "new-cal" && !String(modal).startsWith("edit-cal-"))}
        title={modal === "new" ? "Add coverage rule" : "Edit coverage rule"}
        onClose={() => setModal(null)}
      >
        <div className="grid grid-cols-2 gap-3">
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
          <div><label className="label">Minimum staff *</label>
            <input className="input" type="number" min={1} max={10} value={form.minimum_staff} onChange={(e) => setForm({ ...form, minimum_staff: e.target.value })} /></div>
          <div><label className="label">Maximum staff</label>
            <input className="input" type="number" min={1} max={10} value={form.maximum_staff} onChange={(e) => setForm({ ...form, maximum_staff: e.target.value })} /></div>
          <div><label className="label">Day of week</label>
            <select className="input" value={form.day_of_week} onChange={(e) => setForm({ ...form, day_of_week: e.target.value })}>
              <option value="">Every operating day</option>
              {DOW.map((d, i) => <option key={d} value={i}>{d}</option>)}
            </select></div>
          <div><label className="label">Specific date</label>
            <input className="input" type="date" value={form.specific_date} onChange={(e) => setForm({ ...form, specific_date: e.target.value })} /></div>
          <div><label className="label">Effective from</label>
            <input className="input" type="date" value={form.effective_from} onChange={(e) => setForm({ ...form, effective_from: e.target.value })} /></div>
          <div><label className="label">Effective until</label>
            <input className="input" type="date" value={form.effective_until} onChange={(e) => setForm({ ...form, effective_until: e.target.value })} /></div>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setModal(null)}>Cancel</button>
          <button className="btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save rule"}</button>
        </div>
      </Modal>

      {/* Calendar modal */}
      <Modal
        open={modal === "new-cal" || String(modal || "").startsWith("edit-cal-")}
        title={modal === "new-cal" ? "Add operating calendar" : "Edit operating calendar"}
        onClose={() => setModal(null)}
      >
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">Brand *</label>
            <select className="input" value={form.brand_id} onChange={(e) => setForm({ ...form, brand_id: e.target.value })}>
              <option value="">Select…</option>
              {brands.map((b) => <option key={b.id} value={b.id}>{b.brand_name}</option>)}
            </select></div>
          <div><label className="label">Process (optional override)</label>
            <select className="input" value={form.process_id} onChange={(e) => setForm({ ...form, process_id: e.target.value })}>
              <option value="">Brand-level default</option>
              {processes.map((p) => <option key={p.id} value={p.id}>{p.process_name}</option>)}
            </select></div>
          <div><label className="label">Calendar name</label>
            <input className="input" value={form.calendar_name} onChange={(e) => setForm({ ...form, calendar_name: e.target.value })} /></div>
          <div><label className="label">Operating rule *</label>
            <select className="input" value={form.operating_rule} onChange={(e) => setForm({ ...form, operating_rule: e.target.value })}>
              <option value="seven_day">7-day (incl. Sundays & holidays)</option>
              <option value="daily_except_holidays">Daily, holidays off</option>
              <option value="sundays_holidays_off">Sundays & holidays off</option>
              <option value="custom">Custom weekly schedule</option>
            </select></div>
          {form.operating_rule === "custom" && (
            <div className="col-span-2"><label className="label">Off weekdays (0=Sun … 6=Sat, comma-separated)</label>
              <input className="input" placeholder="0,6" value={form.custom_off} onChange={(e) => setForm({ ...form, custom_off: e.target.value })} /></div>
          )}
          <div><label className="label">Effective from</label>
            <input className="input" type="date" value={form.effective_from} onChange={(e) => setForm({ ...form, effective_from: e.target.value })} /></div>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setModal(null)}>Cancel</button>
          <button className="btn-primary" onClick={saveCalendar} disabled={busy}>{busy ? "Saving…" : "Save calendar"}</button>
        </div>
      </Modal>

      <Confirm
        open={!!confirm}
        title="Delete coverage rule"
        text={`Remove the coverage requirement for ${confirm?.brand_name} · ${confirm?.process_name}? The brand may then have no demand and won't be scheduled.`}
        danger
        onCancel={() => setConfirm(null)}
        onConfirm={async () => {
          try {
            await api(`/coverage/${confirm.id}`, { method: "DELETE" });
            toast.push("success", "Coverage rule deleted.");
            setConfirm(null);
            await load();
          } catch (e: any) { toast.push("error", e.message); }
        }}
      />
    </div>
  );
}
