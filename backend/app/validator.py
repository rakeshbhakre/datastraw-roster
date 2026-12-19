"""Independent roster validator. Re-derives every hard constraint from the
database — it never trusts solver output. A roster with open critical issues
must not be published (enforced in the roster router)."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date

from sqlalchemy.orm import Session

from . import domain, models as m

SEVERITY_RANK = {"critical": 0, "warning": 1, "info": 2}


def validate_roster(db: Session, roster: m.Roster) -> list[dict]:
    """Return list of issue dicts: severity, date, employee/brand/process ids,
    conflict_type, description, suggested_resolution."""
    issues: list[dict] = []
    rows = (
        db.query(m.RosterAssignment)
        .filter(m.RosterAssignment.roster_id == roster.id)
        .all()
    )
    working = [r for r in rows if r.assignment_status == "working"]
    rules = domain.Rules(db)  # preload rule tables once (performance)
    employees = {e.id: e for e in db.query(m.Employee).all()}
    brands = {b.id: b for b in db.query(m.Brand).all()}
    processes = {p.id: p for p in db.query(m.Process).all()}

    def bname(bid):
        return brands[bid].brand_name if bid in brands else f"Brand {bid}"

    def pname(pid):
        return processes[pid].process_code if pid in processes else f"Process {pid}"

    def ename(eid):
        return employees[eid].full_name if eid in employees else f"Employee {eid}"

    # 1. Minimum coverage per (brand, process, date)
    coverage: Counter = Counter((r.brand_id, r.process_id, r.work_date) for r in working)
    dates = sorted({r.work_date for r in rows}) if rows else domain.month_dates(roster.year, roster.month)
    for b in brands.values():
        if b.status != "active":
            continue
        for p in processes.values():
            if p.status != "active":
                continue
            if not rules.has_demand(b.id, p.id):
                continue
            for d in dates:
                req = rules.required_staff(b.id, p.id, d)
                if req == 0:
                    continue
                have = coverage.get((b.id, p.id, d), 0)
                if have < req:
                    issues.append({
                        "severity": "critical", "conflict_type": "coverage_gap",
                        "date": d, "employee_id": None, "brand_id": b.id, "process_id": p.id,
                        "description": f"{b.brand_name} / {p.process_code} on {d.isoformat()}: requires {req} staff, roster has {have}.",
                        "suggested_resolution": "Assign an eligible backup employee or reduce the coverage requirement, then revalidate.",
                    })

    # 2-5. Per-assignment checks: availability, leave, weekly off, calendar, eligibility
    for r in working:
        emp = employees.get(r.employee_id)
        if emp is None:
            continue
        reason = rules.employee_block_reason(emp, r.work_date)
        if reason == "approved_leave":
            issues.append({
                "severity": "critical", "conflict_type": "leave",
                "date": r.work_date, "employee_id": r.employee_id,
                "brand_id": r.brand_id, "process_id": r.process_id,
                "description": f"{ename(r.employee_id)} is on approved leave on {r.work_date.isoformat()} but is rostered for {bname(r.brand_id)} / {pname(r.process_id)}.",
                "suggested_resolution": "Remove the assignment or move it to an eligible backup.",
            })
        elif reason == "weekly_off":
            issues.append({
                "severity": "critical", "conflict_type": "weekly_off",
                "date": r.work_date, "employee_id": r.employee_id,
                "brand_id": r.brand_id, "process_id": r.process_id,
                "description": f"{ename(r.employee_id)} has a fixed weekly off on {r.work_date.isoformat()} but is rostered.",
                "suggested_resolution": "Remove the assignment or change the weekly-off rule (requires revalidation).",
            })
        elif reason == "unavailable":
            issues.append({
                "severity": "critical", "conflict_type": "availability",
                "date": r.work_date, "employee_id": r.employee_id,
                "brand_id": r.brand_id, "process_id": r.process_id,
                "description": f"{ename(r.employee_id)} is marked unavailable on {r.work_date.isoformat()} but is rostered.",
                "suggested_resolution": "Remove the assignment or update availability.",
            })
        if not rules.is_operating(r.brand_id, r.process_id, r.work_date):
            issues.append({
                "severity": "critical", "conflict_type": "calendar",
                "date": r.work_date, "employee_id": r.employee_id,
                "brand_id": r.brand_id, "process_id": r.process_id,
                "description": f"{bname(r.brand_id)} / {pname(r.process_id)} does not operate on {r.work_date.isoformat()} per its calendar.",
                "suggested_resolution": "Remove the assignment or correct the operating calendar.",
            })
        # Eligibility: active assignment covering the date
        elig = [
            a for a in rules.active_assignments(r.work_date, brand_id=r.brand_id, process_id=r.process_id)
            if a.employee_id == r.employee_id
        ]
        if not elig:
            issues.append({
                "severity": "critical", "conflict_type": "eligibility",
                "date": r.work_date, "employee_id": r.employee_id,
                "brand_id": r.brand_id, "process_id": r.process_id,
                "description": f"{ename(r.employee_id)} has no active assignment for {bname(r.brand_id)} / {pname(r.process_id)} on {r.work_date.isoformat()}.",
                "suggested_resolution": "Create an assignment or remove the roster row.",
            })

    # 6. Daily capacity + duplicates
    per_emp_day: Counter = Counter((r.employee_id, r.work_date) for r in working)
    for (eid, d), n in per_emp_day.items():
        emp = employees.get(eid)
        if emp and n > emp.max_daily_workload:
            issues.append({
                "severity": "critical", "conflict_type": "capacity",
                "date": d, "employee_id": eid, "brand_id": None, "process_id": None,
                "description": f"{ename(eid)} is rostered for {n} processes on {d.isoformat()} (limit {emp.max_daily_workload}).",
                "suggested_resolution": "Remove excess assignments or raise the employee's daily workload limit.",
            })
    seen = Counter((r.employee_id, r.brand_id, r.process_id, r.work_date) for r in working)
    for (eid, bid, pid, d), n in seen.items():
        if n > 1:
            issues.append({
                "severity": "critical", "conflict_type": "duplicate",
                "date": d, "employee_id": eid, "brand_id": bid, "process_id": pid,
                "description": f"Duplicate roster row for {ename(eid)} / {bname(bid)} / {pname(pid)} on {d.isoformat()}.",
                "suggested_resolution": "Delete the duplicate row.",
            })

    # 7. Weekly capacity
    per_emp_week: Counter = Counter()
    for r in working:
        iso = r.work_date.isocalendar()
        per_emp_week[(r.employee_id, iso[0] * 100 + iso[1])] += 1
    # count distinct days per week
    days_per_week: dict[tuple[int, int], set] = defaultdict(set)
    for r in working:
        iso = r.work_date.isocalendar()
        days_per_week[(r.employee_id, iso[0] * 100 + iso[1])].add(r.work_date)
    for (eid, wk), days in days_per_week.items():
        emp = employees.get(eid)
        if emp and len(days) > emp.max_weekly_workload:
            issues.append({
                "severity": "critical", "conflict_type": "workload",
                "date": None, "employee_id": eid, "brand_id": None, "process_id": None,
                "description": f"{ename(eid)} works {len(days)} days in week {wk} (limit {emp.max_weekly_workload}).",
                "suggested_resolution": "Remove assignments or raise the weekly workload limit.",
            })

    # 8. Pending leaves overlapping working assignments → warning (not a block)
    for r in working:
        if rules.pending_leave_covers(r.employee_id, r.work_date):
            issues.append({
                "severity": "warning", "conflict_type": "leave",
                "date": r.work_date, "employee_id": r.employee_id,
                "brand_id": r.brand_id, "process_id": r.process_id,
                "description": f"{ename(r.employee_id)} has a PENDING leave request covering {r.work_date.isoformat()} and is rostered. If approved, coverage must be rechecked.",
                "suggested_resolution": "Decide the leave request, then revalidate.",
            })

    issues.sort(key=lambda i: (SEVERITY_RANK.get(i["severity"], 9), i["date"] or date.min))
    return issues
