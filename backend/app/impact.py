"""Change-impact analysis + backup recommendation (deterministic rules).

simulate_change: find affected roster assignments → affected (brand, process,
date) coverage → rank eligible backups. Writes nothing.
apply_change: persists the change + replacements transactionally + audits.
Unaffected assignments are never touched (partial regeneration)."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy.orm import Session

from . import domain, models as m


def _date_range(start: date, end: date) -> list[date]:
    out, d = [], start
    while d <= end:
        out.append(d)
        d += timedelta(days=1)
    return out


def simulate_change(db: Session, roster: m.Roster, employee_id: int,
                    change_type: str, start_date: date, end_date: date,
                    day_of_week: int | None = None) -> dict:
    emp = db.get(m.Employee, employee_id)
    if emp is None:
        raise ValueError("Employee not found")
    dates = _date_range(start_date, end_date)
    if change_type == "weekly_off" and day_of_week is not None:
        dates = [d for d in dates if d.weekday() == day_of_week]

    affected_rows = (
        db.query(m.RosterAssignment)
        .filter(
            m.RosterAssignment.roster_id == roster.id,
            m.RosterAssignment.employee_id == employee_id,
            m.RosterAssignment.assignment_status == "working",
            m.RosterAssignment.work_date.in_(dates),
        )
        .all()
    )
    affected_slots = sorted({(r.brand_id, r.process_id, r.work_date) for r in affected_rows})

    # Coverage after removal
    gaps = []
    for (b, p, d) in affected_slots:
        req = domain.required_staff(db, b, p, d)
        remaining = (
            db.query(m.RosterAssignment)
            .filter(
                m.RosterAssignment.roster_id == roster.id,
                m.RosterAssignment.brand_id == b,
                m.RosterAssignment.process_id == p,
                m.RosterAssignment.work_date == d,
                m.RosterAssignment.assignment_status == "working",
                m.RosterAssignment.employee_id != employee_id,
            )
            .count()
        )
        if remaining < req:
            gaps.append({"brand_id": b, "process_id": p, "date": d,
                         "required": req, "remaining": remaining, "shortfall": req - remaining})

    # Backup candidates per gap (deterministic ranking)
    recommendations = []
    for g in gaps:
        b, p, d = g["brand_id"], g["process_id"], g["date"]
        cands = []
        for a in domain.active_assignments(db, d, brand_id=b, process_id=p):
            if a.employee_id == employee_id:
                continue
            cand = db.get(m.Employee, a.employee_id)
            if cand is None or cand.employment_status != "active":
                continue
            if domain.employee_block_reason(db, cand, d) is not None:
                continue
            # capacity headroom that day
            load = (
                db.query(m.RosterAssignment)
                .filter(
                    m.RosterAssignment.roster_id == roster.id,
                    m.RosterAssignment.employee_id == cand.id,
                    m.RosterAssignment.work_date == d,
                    m.RosterAssignment.assignment_status == "working",
                )
                .count()
            )
            if load >= cand.max_daily_workload:
                continue
            same_pod = cand.pod_id == emp.pod_id
            cands.append({
                "employee_id": cand.id,
                "employee_name": cand.full_name,
                "same_pod": same_pod,
                "current_load": load,
                "headroom": cand.max_daily_workload - load,
                "score": (0 if same_pod else 1, load),
            })
        cands.sort(key=lambda c: c["score"])
        recommendations.append({**g, "backups": cands[:5]})

    return {
        "employee": {"id": emp.id, "name": emp.full_name},
        "change_type": change_type,
        "affected_assignments": len(affected_rows),
        "affected_slots": [
            {"brand_id": b, "process_id": p, "date": d.isoformat()} for (b, p, d) in affected_slots
        ],
        "coverage_gaps": [
            {**g, "date": g["date"].isoformat()} for g in gaps
        ],
        "recommendations": [
            {**r, "date": r["date"].isoformat()} for r in recommendations
        ],
        "unaffected_preserved": True,
    }
