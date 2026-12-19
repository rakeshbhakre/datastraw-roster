export function fmtDate(d: string | Date | null | undefined): string {
  if (!d) return "—";
  const dt = typeof d === "string" ? new Date(d + (d.length === 10 ? "T00:00:00" : "")) : d;
  if (isNaN(dt.getTime())) return String(d);
  return dt.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
}

export function fmtDateTime(d: string | null | undefined): string {
  if (!d) return "—";
  const dt = new Date(d);
  if (isNaN(dt.getTime())) return String(d);
  return dt.toLocaleString("en-GB", {
    day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

export const STATUS_COLORS: Record<string, string> = {
  active: "bg-emerald-50 text-emerald-700 border-emerald-200",
  archived: "bg-slate-100 text-slate-500 border-slate-200",
  draft: "bg-slate-100 text-slate-600 border-slate-200",
  generated: "bg-blue-50 text-blue-700 border-blue-200",
  needs_review: "bg-amber-50 text-amber-700 border-amber-200",
  approved: "bg-indigo-50 text-indigo-700 border-indigo-200",
  published: "bg-emerald-50 text-emerald-700 border-emerald-200",
  archived_roster: "bg-slate-100 text-slate-500 border-slate-200",
  critical: "bg-red-50 text-red-700 border-red-200",
  warning: "bg-amber-50 text-amber-700 border-amber-200",
  info: "bg-blue-50 text-blue-700 border-blue-200",
  informational: "bg-blue-50 text-blue-700 border-blue-200",
  pending: "bg-amber-50 text-amber-700 border-amber-200",
  approved_leave: "bg-emerald-50 text-emerald-700 border-emerald-200",
  rejected: "bg-red-50 text-red-700 border-red-200",
  consumed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  available: "bg-blue-50 text-blue-700 border-blue-200",
  expired: "bg-slate-100 text-slate-500 border-slate-200",
  working: "bg-emerald-50 text-emerald-700 border-emerald-200",
  weekly_off: "bg-slate-100 text-slate-500 border-slate-200",
  leave: "bg-orange-50 text-orange-700 border-orange-200",
  holiday: "bg-purple-50 text-purple-700 border-purple-200",
  unavailable: "bg-red-50 text-red-700 border-red-200",
  open: "bg-red-50 text-red-700 border-red-200",
  resolved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  acknowledged: "bg-amber-50 text-amber-700 border-amber-200",
  fixed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  flexible: "bg-blue-50 text-blue-700 border-blue-200",
  seven_day: "bg-emerald-50 text-emerald-700 border-emerald-200",
  daily_except_holidays: "bg-blue-50 text-blue-700 border-blue-200",
  sundays_holidays_off: "bg-indigo-50 text-indigo-700 border-indigo-200",
  custom: "bg-amber-50 text-amber-700 border-amber-200",
  infeasible: "bg-red-50 text-red-700 border-red-200",
  optimal: "bg-emerald-50 text-emerald-700 border-emerald-200",
  feasible: "bg-blue-50 text-blue-700 border-blue-200",
  unknown: "bg-amber-50 text-amber-700 border-amber-200",
};

export function Badge({ value }: { value: string | null | undefined }) {
  if (!value) return <span className="text-slate-400">—</span>;
  const cls = STATUS_COLORS[value] || "bg-slate-100 text-slate-600 border-slate-200";
  return (
    <span className={`inline-block px-2 py-0.5 text-xs font-medium rounded-full border ${cls}`}>
      {String(value).replace(/_/g, " ")}
    </span>
  );
}
