"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { api, downloadFile } from "@/lib/api";
import { Spinner, Empty, useToast, Modal, Confirm } from "@/lib/ui";
import { Badge, fmtDate, fmtDateTime } from "@/lib/format";
import {
  CheckCircle2, ShieldAlert, Download, RefreshCw, Lock, Unlock,
  Pencil, AlertTriangle, History,
} from "lucide-react";

const MONTHS = ["January","February","March","April","May","June",
  "July","August","September","October","November","December"];

type View = "calendar" | "employee" | "brand" | "process" | "pod";

const CELL: Record<string, { label: string; cls: string }> = {
  working: { label: "W", cls: "bg-emerald-100 text-emerald-800 border-emerald-200" },
  weekly_off: { label: "OFF", cls: "bg-slate-100 text-slate-500 border-slate-200" },
  leave: { label: "LV", cls: "bg-orange-100 text-orange-700 border-orange-200" },
  holiday: { label: "HOL", cls: "bg-purple-100 text-purple-700 border-purple-200" },
  unavailable: { label: "NA", cls: "bg-red-100 text-red-700 border-red-200" },
};

export default function RosterDetailPage() {
  const { id } = useParams<{ id: string }>();
  const toast = useToast();
  const [roster, setRoster] = useState<any>(null);
  const [assignments, setAssignments] = useState<any[]>([]);
  const [validation, setValidation] = useState<any>(null);
  const [conflicts, setConflicts] = useState<any[]>([]);
  const [audit, setAudit] = useState<any[]>([]);
  const [pods, setPods] = useState<any[]>([]);
  const [brands, setBrands] = useState<any[]>([]);
  const [processes, setProcesses] = useState<any[]>([]);
  const [employees, setEmployees] = useState<any[]>([]);
  const [view, setView] = useState<View>("employee");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [editCell, setEditCell] = useState<any>(null);
  const [tab, setTab] = useState<"views" | "conflicts" | "audit">("views");

  // filters
  const [fPod, setFPod] = useState("");
  const [fBrand, setFBrand] = useState("");
  const [fProcess, setFProcess] = useState("");
  const [fEmployee, setFEmployee] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await api<any>(`/rosters/${id}`);
      setRoster(r.roster);
      setAssignments(r.assignments);
      const [v, c, a, pl, br, pr, em] = await Promise.all([
        api<any>(`/rosters/${id}/validation`).catch(() => null),
        api<any[]>(`/rosters/${id}/conflicts`).catch(() => []),
        api<any[]>(`/rosters/${id}/audit`).catch(() => []),
        api<any[]>("/pods").catch(() => []),
        api<any[]>("/brands").catch(() => []),
        api<any[]>("/processes").catch(() => []),
        api<any[]>("/employees").catch(() => []),
      ]);
      setValidation(v); setConflicts(c); setAudit(a);
      setPods(pl); setBrands(br); setProcesses(pr); setEmployees(em);
    } catch (e: any) {
      toast.push("error", e.message);
    } finally {
      setLoading(false);
    }
  }, [id, toast]);

  useEffect(() => { load(); }, [load]);

  async function action(kind: "validate" | "approve" | "publish" | "regenerate") {
    setBusy(true);
    try {
      if (kind === "validate") {
        const v = await api<any>(`/rosters/${id}/validation`, { method: "POST" });
        setValidation(v);
        toast.push(
          v.summary.critical > 0 ? "error" : "success",
          `Validation: ${v.summary.critical} critical, ${v.summary.warning} warning`
        );
      } else if (kind === "approve") {
        await api(`/rosters/${id}/approve`, { method: "POST" });
        toast.push("success", "Roster approved.");
      } else if (kind === "publish") {
        await api(`/rosters/${id}/publish`, { method: "POST" });
        toast.push("success", "Roster published.");
      } else {
        await api(`/rosters/${id}/regenerate`, { method: "POST" });
        toast.push("success", "Roster regenerated.");
      }
      await load();
    } catch (e: any) {
      toast.push("error", e.message);
    } finally { setBusy(false); }
  }

  const year = roster?.year ?? 2026;
  const month = roster?.month ?? 1;
  const daysInMonth = new Date(year, month, 0).getDate();
  const days = Array.from({ length: daysInMonth }, (_, i) => i + 1);
  const dow = (d: number) => new Date(year, month - 1, d).getDay();

  const empById = useMemo(() => Object.fromEntries(employees.map((e) => [e.id, e])), [employees]);
  const brandById = useMemo(() => Object.fromEntries(brands.map((b) => [b.id, b])), [brands]);
  const procById = useMemo(() => Object.fromEntries(processes.map((p) => [p.id, p])), [processes]);
  const podById = useMemo(() => Object.fromEntries(pods.map((p) => [p.id, p])), [pods]);

  const filtered = useMemo(() => {
    return assignments.filter((a) => {
      if (fPod && empById[a.employee_id]?.pod_id !== Number(fPod)) return false;
      if (fBrand && a.brand_id !== Number(fBrand)) return false;
      if (fProcess && a.process_id !== Number(fProcess)) return false;
      if (fEmployee && a.employee_id !== Number(fEmployee)) return false;
      return true;
    });
  }, [assignments, fPod, fBrand, fProcess, fEmployee, empById]);

  const conflictSet = useMemo(() => {
    const s = new Set<string>();
    conflicts.filter((c) => c.severity === "critical" && c.conflict_date).forEach((c) => {
      s.add(`${c.employee_id ?? "*"}|${c.brand_id ?? "*"}|${c.conflict_date}`);
      s.add(`*|${c.brand_id ?? "*"}|${c.conflict_date}`);
    });
    return s;
  }, [conflicts]);

  if (loading) return <Spinner label="Loading roster…" />;
  if (!roster) return <Empty text="Roster not found." />;

  const editable = ["generated", "needs_review", "draft"].includes(roster.status);
  const publishable = validation?.publishable ?? false;

  // ---------- view builders ----------
  function monthRows(): { rows: { key: string; label: string; sub?: string; cells: (string | number)[] }[] } {
    if (view === "employee") {
      const map = new Map<number, any[]>();
      filtered.forEach((a) => {
        if (!map.has(a.employee_id)) map.set(a.employee_id, []);
        map.get(a.employee_id)!.push(a);
      });
      const rows = [...map.entries()].map(([eid, list]) => ({
        key: `e${eid}`,
        label: empById[eid]?.full_name || `#${eid}`,
        sub: empById[eid]?.employee_code,
        cells: days.map((d) => {
          const day = list.filter((a) => a.work_date.startsWith(`${year}-${String(month).padStart(2, "0")}-${String(d).padStart(2, "0")}`));
          if (!day.length) return "";
          if (day.some((a) => a.assignment_status === "leave")) return "leave";
          if (day.some((a) => a.assignment_status === "unavailable")) return "unavailable";
          if (day.some((a) => a.assignment_status === "working")) return "working";
          return day[0].assignment_status;
        }),
      }));
      return { rows };
    }
    if (view === "brand" || view === "process" || view === "pod") {
      const keyOf = (a: any) =>
        view === "brand" ? a.brand_id
        : view === "process" ? `${a.brand_id}|${a.process_id}`
        : empById[a.employee_id]?.pod_id ?? 0;
      const labelOf = (k: any) =>
        view === "brand" ? brandById[k]?.brand_name || `#${k}`
        : view === "process"
          ? `${brandById[k.split("|")[0]]?.brand_name} · ${procById[k.split("|")[1]]?.process_name}`
          : podById[k]?.pod_name || `#${k}`;
      const map = new Map<any, any[]>();
      filtered.forEach((a) => {
        const k = keyOf(a);
        if (!map.has(k)) map.set(k, []);
        map.get(k)!.push(a);
      });
      const rows = [...map.entries()].map(([k, list]) => ({
        key: String(k),
        label: labelOf(k),
        cells: days.map((d) => {
          const ds = `${year}-${String(month).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
          return list.filter((a) => a.work_date === ds && a.assignment_status === "working").length;
        }),
      }));
      return { rows };
    }
    // company calendar: one row per week
    const rows: any[] = [];
    let week: number[] = [];
    for (let d = 1; d <= daysInMonth; d++) {
      week.push(d);
      if (dow(d) === 6 || d === daysInMonth) { rows.push(week); week = []; }
    }
    return {
      rows: rows.map((w, i) => ({
        key: `w${i}`,
        label: `Week ${i + 1}`,
        cells: w.map((d: number) => {
          const ds = `${year}-${String(month).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
          const working = filtered.filter((a) => a.work_date === ds && a.assignment_status === "working").length;
          const off = filtered.filter((a) => a.work_date === ds && a.assignment_status === "weekly_off").length;
          const leave = filtered.filter((a) => a.work_date === ds && a.assignment_status === "leave").length;
          return { d, working, off, leave };
        }).concat(Array.from({ length: 7 - w.length }, () => null)),
      })),
    };
  }

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-xl font-bold text-navy">
              {MONTHS[month - 1]} {year} roster
            </h1>
            <Badge value={roster.status} />
            <Badge value={roster.solver_status} />
            <span className="text-xs text-slate-400">v{roster.version}</span>
          </div>
          <p className="text-sm text-slate-500 mt-0.5">
            Generated {fmtDateTime(roster.generated_at)}
            {roster.published_at && <> · published {fmtDateTime(roster.published_at)}</>}
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <button className="btn-secondary" onClick={() => action("validate")} disabled={busy}>
            <ShieldAlert className="w-4 h-4" /> Validate
          </button>
          <button className="btn-secondary" onClick={() => action("regenerate")} disabled={busy || !editable}>
            <RefreshCw className="w-4 h-4" /> Regenerate
          </button>
          <button className="btn-secondary" onClick={() => downloadFile(`/rosters/${id}/export?format=csv`, `roster-${year}-${month}.csv`)}>
            <Download className="w-4 h-4" /> CSV
          </button>
          <button className="btn-secondary" onClick={() => downloadFile(`/rosters/${id}/export?format=xlsx`, `roster-${year}-${month}.xlsx`)}>
            <Download className="w-4 h-4" /> Excel
          </button>
          {roster.status === "generated" && (
            <button className="btn-secondary" onClick={() => action("approve")} disabled={busy}>
              <CheckCircle2 className="w-4 h-4" /> Approve
            </button>
          )}
          <button
            className="btn-primary"
            onClick={() => action("publish")}
            disabled={busy || !publishable || roster.status === "published"}
            title={publishable ? "" : "Publishing blocked: critical validation issues"}
          >
            Publish
          </button>
        </div>
      </div>

      {/* Validation banner */}
      {validation && (
        <div
          className={`card p-3 flex items-center gap-3 flex-wrap ${
            validation.summary.critical > 0 ? "border-red-200 bg-red-50" : "border-emerald-200 bg-emerald-50"
          }`}
        >
          {validation.summary.critical > 0 ? (
            <AlertTriangle className="w-5 h-5 text-red-600" />
          ) : (
            <CheckCircle2 className="w-5 h-5 text-emerald-600" />
          )}
          <div className="text-sm">
            <p className="font-semibold">
              {validation.summary.critical} critical · {validation.summary.warning} warning ·{" "}
              {validation.summary.info} info
            </p>
            <p className="text-slate-600">
              {validation.publishable
                ? "Independent validation passed — this roster is publishable."
                : "Publishing is blocked until all critical violations are resolved."}
            </p>
          </div>
          {validation.issues.filter((i: any) => i.severity !== "info").length > 0 && (
            <div className="w-full max-h-40 overflow-y-auto mt-1">
              <table className="w-full">
                <thead>
                  <tr><th className="th">Severity</th><th className="th">Type</th><th className="th">Date</th><th className="th">Explanation</th><th className="th">Suggested action</th></tr>
                </thead>
                <tbody>
                  {validation.issues.filter((i: any) => i.severity !== "info").slice(0, 20).map((i: any, idx: number) => (
                    <tr key={idx}>
                      <td className="td"><Badge value={i.severity} /></td>
                      <td className="td">{i.conflict_type}</td>
                      <td className="td">{i.conflict_date ? fmtDate(i.conflict_date) : "—"}</td>
                      <td className="td text-xs">{i.description}</td>
                      <td className="td text-xs text-slate-500">{i.suggested_resolution}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-1 border-b border-slate-200">
        {([
          ["views", "Roster views"],
          ["conflicts", `Conflicts (${conflicts.length})`],
          ["audit", "Audit log"],
        ] as const).map(([k, label]) => (
          <button
            key={k}
            onClick={() => setTab(k)}
            className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
              tab === k ? "border-accent text-accent" : "border-transparent text-slate-500 hover:text-slate-700"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "views" && (
        <div className="space-y-3">
          <div className="flex items-center gap-2 flex-wrap">
            {([
              ["calendar", "Month"],
              ["employee", "By employee"],
              ["brand", "By brand"],
              ["process", "By process"],
              ["pod", "By pod"],
            ] as const).map(([k, label]) => (
              <button
                key={k}
                onClick={() => setView(k)}
                className={view === k ? "btn-primary" : "btn-secondary"}
              >
                {label}
              </button>
            ))}
            <div className="ml-auto flex gap-2 flex-wrap">
              <select className="input !w-40" value={fPod} onChange={(e) => setFPod(e.target.value)}>
                <option value="">All pods</option>
                {pods.map((p) => <option key={p.id} value={p.id}>{p.pod_name}</option>)}
              </select>
              <select className="input !w-40" value={fBrand} onChange={(e) => setFBrand(e.target.value)}>
                <option value="">All brands</option>
                {brands.map((b) => <option key={b.id} value={b.id}>{b.brand_name}</option>)}
              </select>
              <select className="input !w-40" value={fProcess} onChange={(e) => setFProcess(e.target.value)}>
                <option value="">All processes</option>
                {processes.map((p) => <option key={p.id} value={p.id}>{p.process_name}</option>)}
              </select>
              <select className="input !w-44" value={fEmployee} onChange={(e) => setFEmployee(e.target.value)}>
                <option value="">All employees</option>
                {employees.map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
              </select>
            </div>
          </div>

          {editable && (
            <p className="text-xs text-slate-500 flex items-center gap-1">
              <Pencil className="w-3 h-3" /> Click any cell to edit an assignment — changes are revalidated immediately.
            </p>
          )}

          <div className="card overflow-x-auto">
            {view === "calendar" ? (
              <table className="w-full min-w-[900px]">
                <thead>
                  <tr>
                    <th className="th w-28">Week</th>
                    {["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].map((d) => (
                      <th key={d} className="th text-center">{d}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {monthRows().rows.map((r) => (
                    <tr key={r.key}>
                      <td className="td font-medium">{r.label}</td>
                      {r.cells.map((c: any, i: number) => (
                        <td key={i} className="td text-center align-top">
                          {c ? (
                            <div className="text-xs space-y-0.5">
                              <p className="font-bold text-navy text-sm">{c.d}</p>
                              <p className="text-emerald-700">{c.working} working</p>
                              <p className="text-slate-400">{c.off} off</p>
                              {c.leave > 0 && <p className="text-orange-600">{c.leave} leave</p>}
                            </div>
                          ) : (
                            <span className="text-slate-200">·</span>
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <table className="w-full min-w-[900px]">
                <thead>
                  <tr>
                    <th className="th min-w-[200px] sticky left-0 bg-slate-50 z-10">
                      {view === "employee" ? "Employee" : view === "brand" ? "Brand" : view === "process" ? "Brand · Process" : "Pod"}
                    </th>
                    {days.map((d) => (
                      <th key={d} className={`th text-center ${dow(d) === 0 ? "!bg-indigo-50" : ""}`}>
                        {d}
                        <span className="block text-[9px] font-normal text-slate-400">
                          {["Sun","Mon","Tue","Wed","Thu","Fri","Sat"][dow(d)]}
                        </span>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {monthRows().rows.map((r) => (
                    <tr key={r.key} className="hover:bg-slate-50/60">
                      <td className="td sticky left-0 bg-white z-10">
                        <span className="font-medium text-navy">{r.label}</span>
                        {r.sub && <span className="block text-xs text-slate-400">{r.sub}</span>}
                      </td>
                      {r.cells.map((c, i) => {
                        const d = days[i];
                        const ds = `${year}-${String(month).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
                        if (view === "employee") {
                          const empId = Number(r.key.slice(1));
                          const hasConflict = conflictSet.has(`${empId}|*|${ds}`);
                          const meta = CELL[c as string];
                          if (!c) return <td key={i} className="td text-center text-slate-200">·</td>;
                          return (
                            <td
                              key={i}
                              onClick={() => editable && setEditCell({ employee_id: empId, date: ds })}
                              className={`td text-center ${editable ? "cursor-pointer hover:ring-1 hover:ring-accent" : ""} ${hasConflict ? "outline outline-1 -outline-offset-1 outline-red-400" : ""}`}
                              title={`${empById[empId]?.full_name} · ${ds}${hasConflict ? " · CRITICAL CONFLICT" : ""}`}
                            >
                              <span className={`text-[10px] font-bold px-1 py-0.5 rounded border ${meta?.cls || ""}`}>
                                {meta?.label ?? String(c)}
                              </span>
                            </td>
                          );
                        }
                        const n = c as number;
                        const hasConflict = conflictSet.has(`*|${view === "brand" ? r.key.split("|")[0] : r.key}|${ds}`);
                        return (
                          <td key={i} className="td text-center">
                            <span
                              className={`text-xs font-semibold px-1.5 py-0.5 rounded ${
                                n === 0 ? "bg-red-50 text-red-600" : "bg-emerald-50 text-emerald-700"
                              } ${hasConflict ? "ring-1 ring-red-400" : ""}`}
                            >
                              {n}
                            </span>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                  {monthRows().rows.length === 0 && (
                    <tr><td colSpan={days.length + 1}><Empty text="No assignments match the current filters." /></td></tr>
                  )}
                </tbody>
              </table>
            )}
          </div>

          <div className="flex gap-3 text-xs text-slate-500 flex-wrap">
            {Object.entries(CELL).map(([k, v]) => (
              <span key={k} className="flex items-center gap-1">
                <span className={`px-1.5 py-0.5 rounded border font-bold ${v.cls}`}>{v.label}</span>
                {k.replace("_", " ")}
              </span>
            ))}
            <span className="flex items-center gap-1">
              <span className="px-1.5 py-0.5 rounded border font-bold bg-red-50 text-red-600 border-red-200">ring</span>
              critical conflict
            </span>
          </div>
        </div>
      )}

      {tab === "conflicts" && (
        <div className="card overflow-x-auto">
          {conflicts.length === 0 ? (
            <Empty text="No conflicts recorded for this roster." />
          ) : (
            <table className="w-full min-w-[800px]">
              <thead>
                <tr>
                  <th className="th">Severity</th><th className="th">Type</th>
                  <th className="th">Date</th><th className="th">Brand · Process</th>
                  <th className="th">Explanation</th><th className="th">Suggested resolution</th>
                  <th className="th">Status</th>
                </tr>
              </thead>
              <tbody>
                {conflicts.map((c) => (
                  <tr key={c.id}>
                    <td className="td"><Badge value={c.severity} /></td>
                    <td className="td">{c.conflict_type}</td>
                    <td className="td">{c.conflict_date ? fmtDate(c.conflict_date) : "—"}</td>
                    <td className="td">{brandById[c.brand_id]?.brand_name || "—"} · {procById[c.process_id]?.process_name || "—"}</td>
                    <td className="td text-xs">{c.description}</td>
                    <td className="td text-xs text-slate-500">{c.suggested_resolution}</td>
                    <td className="td"><Badge value={c.resolution_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === "audit" && (
        <div className="card p-4">
          <h2 className="text-sm font-semibold text-navy flex items-center gap-1.5 mb-3">
            <History className="w-4 h-4 text-accent" /> Audit log for this roster
          </h2>
          {audit.length === 0 ? (
            <Empty text="No audit entries yet." />
          ) : (
            <ul className="space-y-2">
              {audit.map((a) => (
                <li key={a.id} className="text-sm flex items-start gap-2 border-b border-slate-100 pb-2 last:border-0">
                  <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 shrink-0">
                    {a.action}
                  </span>
                  <span className="text-slate-600 flex-1">
                    {a.entity_name}
                    {a.details && Object.keys(a.details).length > 0 && (
                      <span className="text-xs text-slate-400"> · {JSON.stringify(a.details)}</span>
                    )}
                  </span>
                  <span className="text-xs text-slate-400 shrink-0">{fmtDateTime(a.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {/* Manual edit modal */}
      <EditModal
        cell={editCell}
        rosterId={id}
        assignments={assignments}
        employees={employees}
        onClose={() => setEditCell(null)}
        onSaved={async () => {
          setEditCell(null);
          await load();
          toast.push("success", "Assignment updated and roster revalidated.");
        }}
        onError={(m: string) => toast.push("error", m)}
        rosterStatus={roster.status}
      />
    </div>
  );
}

function EditModal({ cell, rosterId, assignments, employees, onClose, onSaved, onError }: any) {
  const [status, setStatus] = useState("working");
  const [employeeId, setEmployeeId] = useState("");
  const [lock, setLock] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!cell) return;
    const row = assignments.find(
      (a: any) => a.employee_id === cell.employee_id && a.work_date === cell.date
    );
    setStatus(row?.assignment_status || "working");
    setEmployeeId(String(cell.employee_id));
    setLock(row?.is_locked || false);
  }, [cell, assignments]);

  if (!cell) return null;

  async function save() {
    setBusy(true);
    try {
      const orig = assignments.find(
        (a: any) => a.employee_id === cell.employee_id && a.work_date === cell.date
      );
      if (!orig) throw new Error("No roster row found for this cell.");
      await api(`/rosters/${rosterId}/assignments/${orig.id}`, {
        method: "PATCH",
        body: {
          assignment_status: status,
          lock: status === "working" ? lock : false,
          ...(Number(employeeId) !== cell.employee_id ? { employee_id: Number(employeeId) } : {}),
        },
      });
      onSaved();
    } catch (e: any) {
      onError(e.message);
    } finally { setBusy(false); }
  }

  return (
    <Modal open title={`Edit assignment — ${cell.date}`} onClose={onClose}>
      <div className="space-y-4">
        <div>
          <label className="label">Status</label>
          <select className="input" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="working">Working</option>
            <option value="weekly_off">Weekly off</option>
            <option value="leave">Leave</option>
            <option value="holiday">Holiday</option>
            <option value="unavailable">Unavailable</option>
          </select>
        </div>
        <div>
          <label className="label">Employee (reassign)</label>
          <select className="input" value={employeeId} onChange={(e) => setEmployeeId(e.target.value)}>
            {employees.map((e: any) => (
              <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>
            ))}
          </select>
        </div>
        {status === "working" && (
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input type="checkbox" checked={lock} onChange={(e) => setLock(e.target.checked)} />
            <Lock className="w-3.5 h-3.5" /> Lock this assignment (preserved on regeneration)
          </label>
        )}
        <div className="flex justify-end gap-2">
          <button className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" onClick={save} disabled={busy}>
            {busy ? "Saving…" : "Save & revalidate"}
          </button>
        </div>
      </div>
    </Modal>
  );
}
