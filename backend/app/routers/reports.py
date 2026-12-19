"""Reports + dashboard summary (all numbers derived from DB records)."""
from collections import Counter, defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import domain, models as m
from ..auth import get_current_user
from ..database import get_db

router = APIRouter(tags=["reports"])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    employees = db.query(m.Employee).filter(m.Employee.employment_status == "active").count()
    brands = db.query(m.Brand).filter(m.Brand.status == "active").count()
    pods = db.query(m.Pod).filter(m.Pod.status == "active").count()
    processes = db.query(m.Process).filter(m.Process.status == "active").count()
    latest = (db.query(m.Roster).order_by(m.Roster.year.desc(), m.Roster.month.desc(),
                                          m.Roster.version.desc()).first())
    pending_leaves = db.query(m.Leave).filter(m.Leave.status == "pending").count()
    upcoming_holidays = (db.query(m.PublicHoliday)
                         .order_by(m.PublicHoliday.holiday_date).limit(5).all())
    coverage_pct = None
    critical_conflicts = 0
    workload_by_pod = []
    if latest:
        critical_conflicts = db.query(m.Conflict).filter(
            m.Conflict.roster_id == latest.id,
            m.Conflict.severity == "critical",
            m.Conflict.resolution_status == "open").count()
        rows = (db.query(m.RosterAssignment)
                .filter(m.RosterAssignment.roster_id == latest.id,
                        m.RosterAssignment.assignment_status == "working").all())
        dates = sorted({r.work_date for r in db.query(m.RosterAssignment)
                        .filter(m.RosterAssignment.roster_id == latest.id).all()})
        if dates:
            total_req = 0
            covered = 0
            rules = domain.Rules(db)
            cov: Counter = Counter((r.brand_id, r.process_id, r.work_date) for r in rows)
            for b in db.query(m.Brand).filter(m.Brand.status == "active").all():
                for p in db.query(m.Process).filter(m.Process.status == "active").all():
                    if not rules.has_demand(b.id, p.id):
                        continue
                    for d in dates:
                        req = rules.required_staff(b.id, p.id, d)
                        if req:
                            total_req += req
                            covered += min(cov.get((b.id, p.id, d), 0), req)
            coverage_pct = round(100 * covered / total_req, 1) if total_req else 100.0
        # Workload by pod
        emp_pod = {e.id: e.pod_id for e in db.query(m.Employee).all()}
        pod_days: Counter = Counter()
        for r in rows:
            pod_days[emp_pod.get(r.employee_id)] += 1
        for pod in db.query(m.Pod).all():
            workload_by_pod.append({"pod": pod.pod_name, "working_days": pod_days.get(pod.id, 0)})
    total_employees = db.query(m.Employee).count()
    total_brands = db.query(m.Brand).count()
    total_processes = db.query(m.Process).count()
    total_pods = db.query(m.Pod).count()
    pending_rows = (db.query(m.Leave).filter(m.Leave.status == "pending")
                    .order_by(m.Leave.start_date).limit(6).all())
    emp_names = {e.id: e.full_name for e in db.query(m.Employee).all()}
    activity = (db.query(m.AuditLog).order_by(m.AuditLog.id.desc()).limit(8).all())
    months = ["January","February","March","April","May","June","July","August",
              "September","October","November","December"]
    current_roster = None
    if latest:
        current_roster = {
            "id": latest.id, "label": f"{months[latest.month - 1]} {latest.year}",
            "month": latest.month, "year": latest.year, "status": latest.status,
            "solver_status": latest.solver_status, "version": latest.version,
            "generated_at": latest.generated_at, "published_at": latest.published_at,
        }
    total_slots = None
    covered_slots = None
    if coverage_pct is not None and latest:
        # derive slot counts from percentage denominator when available
        total_slots = getattr(latest, "total_demand_slots", None)
        covered_slots = (round(coverage_pct / 100 * total_slots)
                         if total_slots else None)
    return {
        "employees": total_employees, "brands": total_brands, "pods": total_pods,
        "processes": total_processes,
        "active_employees": employees, "active_brands": brands,
        "active_processes": processes, "active_pods": pods,
        "latest_roster": ({ "id": latest.id, "month": latest.month, "year": latest.year,
                            "status": latest.status, "solver_status": latest.solver_status}
                          if latest else None),
        "current_roster": current_roster,
        "coverage": {"pct": coverage_pct, "total_slots": total_slots,
                     "covered_slots": covered_slots},
        "coverage_pct": coverage_pct,
        "critical_conflicts": critical_conflicts,
        "unresolved_critical": critical_conflicts,
        "pending_leaves": pending_leaves,
        "pending_leave_requests": [
            {"id": lv.id, "employee_id": lv.employee_id,
             "employee_name": emp_names.get(lv.employee_id, f"#{lv.employee_id}"),
             "start_date": lv.start_date, "end_date": lv.end_date, "status": lv.status}
            for lv in pending_rows],
        "upcoming_holidays": [
            {"id": h.id, "holiday_name": h.holiday_name, "holiday_date": h.holiday_date,
             "name": h.holiday_name, "date": h.holiday_date, "region": h.region}
            for h in upcoming_holidays],
        "workload_by_pod": workload_by_pod,
        "recent_activity": [
            {"id": a.id, "action": a.action,
             "entity_name": (a.details or {}).get("label")
                            or f"{a.entity_type} #{a.entity_id}"
                            if a.entity_id else a.entity_type,
             "details": a.details, "created_at": a.created_at}
            for a in activity],
    }
# ---------------- Period-based reports ----------------
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July",
               "August", "September", "October", "November", "December"]


def _resolve_roster(db: Session, roster_id: int | None, month: int | None,
                    year: int | None) -> m.Roster | None:
    if roster_id:
        return db.get(m.Roster, roster_id)
    if month and year:
        rows = (db.query(m.Roster)
                .filter(m.Roster.month == month, m.Roster.year == year)
                .order_by(m.Roster.id.desc()).all())
        for r in rows:
            if r.status in ("published", "approved", "generated"):
                return r
        return rows[0] if rows else None
    return (db.query(m.Roster).order_by(m.Roster.id.desc()).first())


def _period_dates(db: Session, roster: m.Roster | None, month: int, year: int) -> list:
    import calendar as _cal
    if roster:
        dates = sorted({a.work_date for a in db.query(m.RosterAssignment)
                        .filter(m.RosterAssignment.roster_id == roster.id).all()})
        if dates:
            return dates
    last = _cal.monthrange(year, month)[1]
    return [__import__("datetime").date(year, month, d) for d in range(1, last + 1)]


def _demand_rows(db: Session, dates: list, with_coverage: bool = False):
    """Required slots per brand×process for the period (demand-scoped)."""
    cov_map: Counter = Counter()
    if with_coverage:
        cov_map = None  # filled by caller when roster rows provided
    out = []
    rules = domain.Rules(db)
    brands = db.query(m.Brand).filter(m.Brand.status == "active").all()
    processes = db.query(m.Process).filter(m.Process.status == "active").all()
    employees = db.query(m.Employee).filter(m.Employee.employment_status == "active").all()
    active_ids = {e.id for e in employees}
    for b in brands:
        for p in processes:
            if not rules.has_demand(b.id, p.id):
                continue
            req_total = 0
            op_days = 0
            min_staff_seen = 0
            for d in dates:
                if not rules.is_operating(b.id, p.id, d):
                    continue
                op_days += 1
                req = rules.required_staff(b.id, p.id, d)
                if req:
                    req_total += req
                    min_staff_seen = max(min_staff_seen, req)
            if req_total == 0 and op_days == 0:
                continue
            eligible = [a for a in rules.eligible_assignments(b.id, p.id, dates)
                        if a.employee_id in active_ids]
            out.append({"brand_process_id": f"{b.id}-{p.id}", "brand_id": b.id,
                        "process_id": p.id, "brand_name": b.brand_name,
                        "process_name": p.process_name,
                        "min_staff": min_staff_seen, "required_slots": req_total,
                        "operating_days": op_days,
                        "eligible_employees": len(eligible)})
    return out


@router.get("/reports/coverage")
def report_coverage(roster_id: int | None = None, month: int | None = None,
                    year: int | None = None, db: Session = Depends(get_db),
                    user: m.User = Depends(get_current_user)):
    roster = _resolve_roster(db, roster_id, month, year)
    month = roster.month if roster else (month or 1)
    year = roster.year if roster else (year or 2026)
    dates = _period_dates(db, roster, month, year)
    rows = _demand_rows(db, dates)
    total_required = sum(r["required_slots"] for r in rows)
    op_days = max((r["operating_days"] for r in rows), default=0)
    eligible_total = len({e.id for r in rows
                          for e in domain.eligible_employees(
                              db, r["brand_id"], r["process_id"], dates)})
    out_rows = []
    if roster:
        rules2 = domain.Rules(db)
        working = (db.query(m.RosterAssignment)
                   .filter(m.RosterAssignment.roster_id == roster.id,
                           m.RosterAssignment.assignment_status == "working").all())
        cov: Counter = Counter((a.brand_id, a.process_id, a.work_date) for a in working)
        for r in rows:
            covered = sum(min(cov.get((r["brand_id"], r["process_id"], d), 0),
                              rules2.required_staff(r["brand_id"], r["process_id"], d))
                          for d in dates)
            out_rows.append({**r, "covered_slots": covered,
                             "coverage_pct": round(100 * covered / r["required_slots"], 1)
                             if r["required_slots"] else 100.0})
    else:
        out_rows = [{**r, "covered_slots": None, "coverage_pct": None} for r in rows]
    return {"roster_id": roster.id if roster else None,
            "month": month, "year": year, "label": f"{MONTH_NAMES[month-1]} {year}",
            "operating_days": op_days,
            "total_required_slots": total_required,
            "eligible_employees": eligible_total,
            "brand_processes": out_rows}


@router.get("/reports/workload")
def report_workload(roster_id: int | None = None, month: int | None = None,
                    year: int | None = None, db: Session = Depends(get_db),
                    user: m.User = Depends(get_current_user)):
    roster = _resolve_roster(db, roster_id, month, year)
    if not roster:
        return {"roster_id": None, "total_working_days": 0, "avg_days_per_employee": 0,
                "min_days": 0, "max_days": 0, "stddev": 0, "employees": []}
    rows = (db.query(m.RosterAssignment)
            .filter(m.RosterAssignment.roster_id == roster.id,
                    m.RosterAssignment.assignment_status == "working").all())
    per_emp = Counter(r.employee_id for r in rows)
    employees = {e.id: e.full_name for e in db.query(m.Employee).all()}
    vals = list(per_emp.values())
    total = sum(vals)
    avg = round(total / len(vals), 1) if vals else 0
    if vals:
        var = sum((v - avg) ** 2 for v in vals) / len(vals)
        stddev = round(var ** 0.5, 1)
    else:
        stddev = 0
    return {"roster_id": roster.id, "total_working_days": total,
            "avg_days_per_employee": avg,
            "min_days": min(vals) if vals else 0,
            "max_days": max(vals) if vals else 0, "stddev": stddev,
            "employees": [{"employee_id": eid, "employee_name": employees.get(eid, f"#{eid}"),
                           "working_days": n}
                          for eid, n in per_emp.most_common()]}


@router.get("/reports/weekly-offs")
def report_weekly_offs(roster_id: int | None = None, month: int | None = None,
                       year: int | None = None, db: Session = Depends(get_db),
                       user: m.User = Depends(get_current_user)):
    roster = _resolve_roster(db, roster_id, month, year)
    if not roster:
        return {"roster_id": None, "max_off_days": 0, "employees": []}
    rows = (db.query(m.RosterAssignment)
            .filter(m.RosterAssignment.roster_id == roster.id,
                    m.RosterAssignment.assignment_status == "weekly_off").all())
    per_emp = Counter(r.employee_id for r in rows)
    employees = {e.id: e.full_name for e in db.query(m.Employee).all()}
    return {"roster_id": roster.id,
            "max_off_days": max(per_emp.values()) if per_emp else 0,
            "employees": [{"employee_id": eid, "employee_name": employees.get(eid, f"#{eid}"),
                           "off_days": n} for eid, n in per_emp.most_common()]}


def _utilisation_payload(db: Session, roster: m.Roster | None) -> dict:
    import calendar as _cal
    if not roster:
        return {"roster_id": None, "operating_days": 0, "avg_utilisation": 0,
                "avg_weekly_workload": 0, "employees": []}
    all_rows = db.query(m.RosterAssignment).filter(
        m.RosterAssignment.roster_id == roster.id).all()
    dates = sorted({a.work_date for a in all_rows}) or [roster.created_at.date()] \
        if hasattr(roster, "created_at") else []
    operating_days = len(dates)
    per_emp = Counter(a.employee_id for a in all_rows if a.assignment_status == "working")
    emps = {e.id: e for e in db.query(m.Employee).all()}
    days_in_month = _cal.monthrange(roster.year, roster.month)[1]
    weeks = days_in_month / 7.0
    out = []
    for eid, n in per_emp.most_common():
        e = emps.get(eid)
        monthly_cap = int((e.max_weekly_workload or 6) * weeks) if e else 0
        out.append({"employee_id": eid,
                    "employee_name": e.full_name if e else f"#{eid}",
                    "working_days": n,
                    "weekly_capacity": e.max_weekly_workload if e else None,
                    "monthly_capacity": monthly_cap,
                    "utilisation": round(100 * n / monthly_cap, 1) if monthly_cap else 0})
    avg_util = round(sum(o["utilisation"] for o in out) / len(out), 1) if out else 0
    avg_weekly = round(sum(o["working_days"] for o in out) / weeks / len(out), 1) if out else 0
    return {"roster_id": roster.id, "operating_days": operating_days,
            "avg_utilisation": avg_util, "avg_weekly_workload": avg_weekly,
            "employees": out}


@router.get("/reports/utilisation")
@router.get("/reports/employee-utilisation")
def report_utilisation(roster_id: int | None = None, month: int | None = None,
                       year: int | None = None, db: Session = Depends(get_db),
                       user: m.User = Depends(get_current_user)):
    return _utilisation_payload(db, _resolve_roster(db, roster_id, month, year))


@router.get("/reports/export")
def export_reports(format: str = "xlsx", roster_id: int | None = None,
                   month: int | None = None, year: int | None = None,
                   db: Session = Depends(get_db),
                   user: m.User = Depends(get_current_user)):
    """Multi-sheet Excel export: coverage, workload, weekly-offs, utilisation."""
    from io import BytesIO
    from fastapi.responses import StreamingResponse
    from openpyxl import Workbook

    roster = _resolve_roster(db, roster_id, month, year)
    month = roster.month if roster else (month or 1)
    year = roster.year if roster else (year or 2026)
    dates = _period_dates(db, roster, month, year)
    cov = report_coverage(roster.id if roster else None, month, year, db, user)
    wl = report_workload(roster.id if roster else None, month, year, db, user)
    wo = report_weekly_offs(roster.id if roster else None, month, year, db, user)
    ut = _utilisation_payload(db, roster)

    wb = Workbook()
    ws = wb.active
    ws.title = "coverage"
    ws.append(["Brand", "Process", "Required", "Covered", "Coverage %",
               "Eligible employees"])
    for r in cov["brand_processes"]:
        ws.append([r["brand_name"], r["process_name"], r["required_slots"],
                   r["covered_slots"], r["coverage_pct"], r["eligible_employees"]])
    ws2 = wb.create_sheet("workload")
    ws2.append(["Employee", "Working days"])
    for r in wl["employees"]:
        ws2.append([r["employee_name"], r["working_days"]])
    ws3 = wb.create_sheet("weekly_offs")
    ws3.append(["Employee", "Weekly off days"])
    for r in wo["employees"]:
        ws3.append([r["employee_name"], r["off_days"]])
    ws4 = wb.create_sheet("utilisation")
    ws4.append(["Employee", "Working days", "Weekly capacity", "Utilisation %"])
    for r in ut["employees"]:
        ws4.append([r["employee_name"], r["working_days"], r["weekly_capacity"],
                    r["utilisation"]])
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    fname = f"reports-{year}-{month:02d}.xlsx"
    return StreamingResponse(buf, media_type=(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        headers={"Content-Disposition": f'attachment; filename="{fname}"'})
