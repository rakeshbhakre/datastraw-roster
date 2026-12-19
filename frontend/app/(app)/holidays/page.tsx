"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Spinner, Empty, useToast, Modal, Confirm } from "@/lib/ui";
import { Badge, fmtDate } from "@/lib/format";
import { Plus, Trash2 } from "lucide-react";

export default function HolidaysPage() {
  const [rows, setRows] = useState<any[]>([]);
  const [brands, setBrands] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [modal, setModal] = useState(false);
  const [form, setForm] = useState<any>({ holiday_name: "", holiday_date: "", region: "IN", brand_id: "", description: "" });
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState<any>(null);
  const toast = useToast();

  const load = useCallback(async () => {
    try {
      const [h, b] = await Promise.all([api<any[]>("/holidays"), api<any[]>("/brands")]);
      setRows(h); setBrands(b);
    } catch (e: any) { toast.push("error", e.message); }
    finally { setLoading(false); }
  }, [toast]);
  useEffect(() => { load(); }, [load]);

  async function save() {
    setBusy(true);
    try {
      const body: any = {
        holiday_name: form.holiday_name, holiday_date: form.holiday_date,
        region: form.region || null, description: form.description || "",
        ...(form.brand_id ? { brand_id: Number(form.brand_id) } : {}),
      };
      await api("/holidays", { method: "POST", body });
      toast.push("success", "Holiday added.");
      setModal(false);
      await load();
    } catch (e: any) { toast.push("error", e.message); }
    finally { setBusy(false); }
  }

  async function remove(h: any) {
    try {
      await api(`/holidays/${h.id}`, { method: "DELETE" });
      toast.push("success", "Holiday removed.");
      setConfirm(null);
      await load();
    } catch (e: any) { toast.push("error", e.message); }
  }

  if (loading) return <Spinner label="Loading holidays…" />;

  const companyWide = rows.filter((h) => !h.brand_name);
  const brandSpecific = rows.filter((h) => h.brand_name);

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-navy">Public Holidays</h1>
          <p className="text-sm text-slate-500">
            Company-wide and brand-specific holidays. Whether a holiday is a day off depends on each
            brand&apos;s operating calendar — seven-day brands keep operating.
          </p>
        </div>
        <button className="btn-primary" onClick={() => {
          setModal(true);
          setForm({ holiday_name: "", holiday_date: "", region: "IN", brand_id: "", description: "" });
        }}>
          <Plus className="w-4 h-4" /> Add holiday
        </button>
      </div>

      <div className="grid lg:grid-cols-2 gap-4">
        <div className="card overflow-x-auto">
          <div className="px-4 py-3 border-b border-slate-200 font-semibold text-navy text-sm">
            Company-wide ({companyWide.length})
          </div>
          {companyWide.length === 0 ? <Empty text="No company-wide holidays." /> : (
            <table className="w-full">
              <thead><tr><th className="th">Date</th><th className="th">Name</th><th className="th">Region</th><th className="th"></th></tr></thead>
              <tbody>
                {companyWide.map((h) => (
                  <tr key={h.id} className="hover:bg-slate-50">
                    <td className="td">{fmtDate(h.holiday_date)}</td>
                    <td className="td font-medium text-navy">{h.holiday_name}</td>
                    <td className="td text-slate-500">{h.region || "all"}</td>
                    <td className="td text-right">
                      <button className="btn-secondary !px-2" onClick={() => setConfirm(h)}>
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card overflow-x-auto">
          <div className="px-4 py-3 border-b border-slate-200 font-semibold text-navy text-sm">
            Brand-specific ({brandSpecific.length})
          </div>
          {brandSpecific.length === 0 ? <Empty text="No brand-specific holidays." /> : (
            <table className="w-full">
              <thead><tr><th className="th">Date</th><th className="th">Name</th><th className="th">Brand</th><th className="th"></th></tr></thead>
              <tbody>
                {brandSpecific.map((h) => (
                  <tr key={h.id} className="hover:bg-slate-50">
                    <td className="td">{fmtDate(h.holiday_date)}</td>
                    <td className="td font-medium text-navy">{h.holiday_name}</td>
                    <td className="td"><Badge value="brand" /> {h.brand_name}</td>
                    <td className="td text-right">
                      <button className="btn-secondary !px-2" onClick={() => setConfirm(h)}>
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      <Modal open={modal} title="Add public holiday" onClose={() => setModal(false)}>
        <div className="space-y-3">
          <div><label className="label">Holiday name *</label>
            <input className="input" value={form.holiday_name} onChange={(e) => setForm({ ...form, holiday_name: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Date *</label>
              <input className="input" type="date" value={form.holiday_date} onChange={(e) => setForm({ ...form, holiday_date: e.target.value })} /></div>
            <div><label className="label">Region</label>
              <input className="input" placeholder="IN" value={form.region} onChange={(e) => setForm({ ...form, region: e.target.value })} /></div>
          </div>
          <div><label className="label">Apply to brand (optional)</label>
            <select className="input" value={form.brand_id} onChange={(e) => setForm({ ...form, brand_id: e.target.value })}>
              <option value="">All brands (company-wide)</option>
              {brands.map((b) => <option key={b.id} value={b.id}>{b.brand_name}</option>)}
            </select></div>
          <div><label className="label">Description</label>
            <input className="input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setModal(false)}>Cancel</button>
          <button className="btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Add holiday"}</button>
        </div>
      </Modal>

      <Confirm
        open={!!confirm}
        title="Delete holiday"
        text={`Delete "${confirm?.holiday_name}" (${fmtDate(confirm?.holiday_date)})? Existing rosters are not changed until regeneration.`}
        danger
        onConfirm={() => remove(confirm)}
        onCancel={() => setConfirm(null)}
      />
    </div>
  );
}
