"""Roster APIs: generate, validate, approve, publish, regenerate,
manual edit, change impact, conflicts, export, audit."""
import csv
import io
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from .. import domain, impact, scheduler, validator
from ..auth import get_current_user, require_role
from ..database import get_db
from .. import models as m
from ..schemas import ApplyChangeIn, GenerateRequest, ManualEditIn, SimulateChangeIn

router = APIRouter(tags=["rosters"])
mgr = require_role("admin", "manager")


def _roster_out(r: m.Roster):
    return {"id": r.id, "month": r.month, "year": r.year, "status": r.status,
            "version": r.version, "solver_status": r.solver_status,
            "generated_at": r.generated_at, "published_at": r.published_at}


def _persist_assignments(db, roster: m.Roster, assignments: list[dict]):
    for a in assignments:
        db.add(m.RosterAssignment(
            roster_id=roster.id, employee_id=a["employee_id"],
            brand_id=a.get("brand_id"), process_id=a.get("process_id"),
            work_date=a["work_date"], assignment_status=a["assignment_status"],
            is_locked=a.get("is_locked", False)))


def _persist_conflicts(db, roster: m.Roster, diagnostics: list[dict]):
    for d in diagnostics:
        db.add(m.Conflict(
            roster_id=roster.id, brand_id=d["brand_id"], process_id=d["process_id"],
            conflict_date=d["date"], conflict_type="coverage_gap", severity="critical",
            description=d["description"], suggested_resolution=d["suggested_resolution"],
            resolution_status="open"))


@router.post("/rosters/generate", status_code=201)
@router.post("/rosters/monthly", status_code=201)  # proxy-safe alias
def generate_roster(payload: GenerateRequest, db: Session = Depends(get_db),
                    user: m.User = Depends(mgr)):
    result = scheduler.solve_month(db, payload.year, payload.month,
                                   payload.pod_ids, payload.brand_ids,
                                   payload.time_limit_seconds)
    # Version: increment if a roster already exists for this month
    existing = (db.query(m.Roster)
                .filter(m.Roster.year == payload.year, m.Roster.month == payload.month)
                .order_by(m.Roster.version.desc()).first())
    version = (existing.version + 1) if existing else 1
    roster = m.Roster(month=payload.month, year=payload.year,
                      status="draft", generated_by=user.id, version=version,
                      solver_status=result["solver_status"],
                      generated_at=datetime.utcnow())
    db.add(roster)
    db.flush()
    _persist_assignments(db, roster, result["assignments"])
    _persist_conflicts(db, roster, result["diagnostics"])
    if result["solver_status"] in ("optimal", "feasible"):
        roster.status = "generated"
    else:
        roster.status = "draft"  # infeasible/unknown: saved for review, never published as valid
    domain.audit(db, user.id, "roster.generate", "roster", roster.id,
                 {"month": payload.month, "year": payload.year,
                  "solver_status": result["solver_status"], "stats": result["stats"]})
    db.commit()
    db.refresh(roster)
    return {**_roster_out(roster), "diagnostics": [
        {**d, "date": d["date"].isoformat()} for d in result["diagnostics"]],
        "stats": result["stats"]}


@router.get("/rosters")
def list_rosters(db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    rows = db.query(m.Roster).order_by(m.Roster.year.desc(), m.Roster.month.desc(),
                                       m.Roster.version.desc()).all()
    return [_roster_out(r) for r in rows]


@router.get("/rosters/{roster_id}")
def get_roster(roster_id: int, db: Session = Depends(get_db),
               user: m.User = Depends(get_current_user)):
    r = db.get(m.Roster, roster_id)
    if not r:
        raise HTTPException(404, "Roster not found")
    rows = (db.query(m.RosterAssignment)
            .filter(m.RosterAssignment.roster_id == roster_id)
            .order_by(m.RosterAssignment.work_date, m.RosterAssignment.employee_id).all())
    employees = {e.id: e.full_name for e in db.query(m.Employee).all()}
    brands = {b.id: b.brand_name for b in db.query(m.Brand).all()}
    processes = {p.id: p.process_name for p in db.query(m.Process).all()}
    return {
        "roster": _roster_out(r),
        "assignments": [{
            "id": a.id, "employee_id": a.employee_id,
            "employee_name": employees.get(a.employee_id),
            "brand_id": a.brand_id, "brand_name": brands.get(a.brand_id),
            "process_id": a.process_id, "process_name": processes.get(a.process_id),
            "work_date": a.work_date, "assignment_status": a.assignment_status,
            "is_locked": a.is_locked,
        } for a in rows],
    }


@router.get("/rosters/{roster_id}/assignments")
def roster_assignments(roster_id: int, employee_id: int | None = None,
                       brand_id: int | None = None, process_id: int | None = None,
                       status: str | None = None,
                       db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    r = db.get(m.Roster, roster_id)
    if not r:
        raise HTTPException(404, "Roster not found")
    q = db.query(m.RosterAssignment).filter(m.RosterAssignment.roster_id == roster_id)
    if employee_id is not None:
        q = q.filter(m.RosterAssignment.employee_id == employee_id)
    if brand_id is not None:
        q = q.filter(m.RosterAssignment.brand_id == brand_id)
    if process_id is not None:
        q = q.filter(m.RosterAssignment.process_id == process_id)
    if status:
        q = q.filter(m.RosterAssignment.assignment_status == status)
    rows = q.order_by(m.RosterAssignment.work_date, m.RosterAssignment.employee_id).all()
    employees = {e.id: e.full_name for e in db.query(m.Employee).all()}
    brands = {b.id: b.brand_name for b in db.query(m.Brand).all()}
    processes = {p.id: p.process_code for p in db.query(m.Process).all()}
    return [{
        "id": a.id, "employee_id": a.employee_id,
        "employee_name": employees.get(a.employee_id),
        "brand_id": a.brand_id, "brand_name": brands.get(a.brand_id) if a.brand_id else None,
        "process_id": a.process_id, "process_code": processes.get(a.process_id) if a.process_id else None,
        "work_date": a.work_date, "assignment_status": a.assignment_status,
        "is_locked": a.is_locked,
    } for a in rows]


def _validate_and_persist(db: Session, r: m.Roster) -> dict:
    issues = validator.validate_roster(db, r)
    # Persist validation issues as conflicts: replace ALL previous conflicts
    # for this roster so stale findings (e.g. from an older rule version) can
    # never accumulate and block publishing forever.
    db.query(m.Conflict).filter(m.Conflict.roster_id == r.id).delete(
        synchronize_session=False)
    for i in issues:
        db.add(m.Conflict(roster_id=r.id, employee_id=i["employee_id"],
                          brand_id=i["brand_id"], process_id=i["process_id"],
                          conflict_date=i["date"], conflict_type=i["conflict_type"],
                          severity=i["severity"], description=i["description"],
                          suggested_resolution=i["suggested_resolution"],
                          resolution_status="open"))
    db.commit()
    summary = {"critical": sum(1 for i in issues if i["severity"] == "critical"),
               "warning": sum(1 for i in issues if i["severity"] == "warning"),
               "info": sum(1 for i in issues if i["severity"] == "info")}
    return {"roster_id": r.id, "summary": summary,
            "publishable": summary["critical"] == 0,
            "issues": [{**i, "date": i["date"].isoformat() if i["date"] else None}
                       for i in issues]}


@router.get("/rosters/{roster_id}/validation")
@router.post("/rosters/{roster_id}/validation")
def roster_validation(roster_id: int, db: Session = Depends(get_db),
                      user: m.User = Depends(get_current_user)):
    r = db.get(m.Roster, roster_id)
    if not r:
        raise HTTPException(404, "Roster not found")
    return _validate_and_persist(db, r)


@router.post("/rosters/{roster_id}/approve")
def approve_roster(roster_id: int, db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    r = db.get(m.Roster, roster_id)
    if not r:
        raise HTTPException(404, "Roster not found")
    if r.status not in ("generated", "needs_review", "draft"):
        raise HTTPException(409, f"Cannot approve roster in status {r.status}")
    r.status = "approved"
    domain.audit(db, user.id, "roster.approve", "roster", r.id, {})
    db.commit()
    return _roster_out(r)


@router.post("/rosters/{roster_id}/publish")
def publish_roster(roster_id: int, db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    r = db.get(m.Roster, roster_id)
    if not r:
        raise HTTPException(404, "Roster not found")
    if r.status not in ("approved", "generated", "needs_review"):
        raise HTTPException(409, f"Cannot publish roster in status {r.status}")
    issues = validator.validate_roster(db, r)
    critical = [i for i in issues if i["severity"] == "critical"]
    if critical:
        raise HTTPException(409, {
            "message": "Roster has unresolved critical violations and cannot be published",
            "critical_count": len(critical),
            "first_issues": [{**i, "date": i["date"].isoformat() if i["date"] else None}
                             for i in critical[:5]],
        })
    r.status = "published"
    r.published_at = datetime.utcnow()
    domain.audit(db, user.id, "roster.publish", "roster", r.id,
                 {"critical_issues": 0})
    db.commit()
    return _roster_out(r)


@router.post("/rosters/{roster_id}/regenerate")
def regenerate_roster(roster_id: int, db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    r = db.get(m.Roster, roster_id)
    if not r:
        raise HTTPException(404, "Roster not found")
    return generate_roster(GenerateRequest(month=r.month, year=r.year), db, user)


@router.post("/rosters/{roster_id}/edit")
def manual_edit(roster_id: int, payload: ManualEditIn, db: Session = Depends(get_db),
                user: m.User = Depends(mgr)):
    """Manual roster edit with immediate revalidation of affected rows.
    Returns impact (validation issues on the edited rows) BEFORE the caller
    considers the change final — the edit is applied, then revalidated, and
    the response reports any new critical issues."""
    r = db.get(m.Roster, roster_id)
    if not r:
        raise HTTPException(404, "Roster not found")
    if r.status == "published":
        raise HTTPException(409, "Published rosters are read-only")
    row = db.get(m.RosterAssignment, payload.assignment_id)
    if not row or row.roster_id != roster_id:
        raise HTTPException(404, "Roster assignment not found in this roster")

    if payload.action == "remove":
        db.delete(row)
    elif payload.action == "lock":
        row.is_locked = True
    elif payload.action == "unlock":
        row.is_locked = False
    elif payload.action == "reassign":
        if payload.employee_id is not None:
            row.employee_id = payload.employee_id
        if payload.brand_id is not None:
            row.brand_id = payload.brand_id
        if payload.process_id is not None:
            row.process_id = payload.process_id
        if payload.work_date is not None:
            row.work_date = payload.work_date
        row.assignment_status = "working"
    elif payload.action == "add":
        if not all([payload.employee_id, payload.brand_id, payload.process_id, payload.work_date]):
            raise HTTPException(422, "add requires employee_id, brand_id, process_id, work_date")
        row = m.RosterAssignment(roster_id=roster_id, employee_id=payload.employee_id,
                                 brand_id=payload.brand_id, process_id=payload.process_id,
                                 work_date=payload.work_date, assignment_status="working")
        db.add(row)
    else:
        raise HTTPException(422, f"Unknown action {payload.action}")

    db.flush()
    # Revalidate the whole roster (cheap at this scale) and report impact
    issues = validator.validate_roster(db, r)
    critical = [i for i in issues if i["severity"] == "critical"]
    domain.audit(db, user.id, "roster.manual_edit", "roster", roster_id,
                 {"action": payload.action, "assignment_id": payload.assignment_id,
                  "critical_after": len(critical)})
    db.commit()
    return {"ok": True, "action": payload.action,
            "critical_issues_after": len(critical),
            "issues": [{**i, "date": i["date"].isoformat() if i["date"] else None}
                       for i in issues[:20]]}


@router.post("/rosters/{roster_id}/simulate-change")
def simulate_change(roster_id: int, payload: SimulateChangeIn,
                    db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    r = db.get(m.Roster, roster_id)
    if not r:
        raise HTTPException(404, "Roster not found")
    return impact.simulate_change(db, r, payload.employee_id, payload.change_type,
                                  payload.start_date, payload.end_date, payload.day_of_week)


@router.post("/rosters/{roster_id}/apply-change")
def apply_change(roster_id: int, payload: ApplyChangeIn,
                 db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    """Apply a change (availability/leave/weekly-off) + chosen replacements,
    transactionally. Unaffected assignments are preserved."""
    r = db.get(m.Roster, roster_id)
    if not r:
        raise HTTPException(404, "Roster not found")
    if r.status == "published":
        raise HTTPException(409, "Published rosters are read-only")
    emp = db.get(m.Employee, payload.employee_id)
    if not emp:
        raise HTTPException(404, "Employee not found")

    # 1. Persist the underlying change
    if payload.change_type == "unavailable":
        for d in domain.month_dates(r.year, r.month):
            if payload.start_date <= d <= payload.end_date:
                db.merge(m.Availability(employee_id=emp.id, date=d,
                                        availability_status="unavailable",
                                        reason="Change applied via roster impact"))
    elif payload.change_type == "leave":
        db.add(m.Leave(employee_id=emp.id, start_date=payload.start_date,
                       end_date=payload.end_date, leave_type="planned",
                       status="approved", reason="Change applied via roster impact",
                       approved_by=user.id))
    elif payload.change_type == "weekly_off" and payload.day_of_week is not None:
        db.add(m.WeeklyOff(employee_id=emp.id, day_of_week=payload.day_of_week,
                           effective_from=payload.start_date,
                           effective_until=payload.end_date, is_fixed=True))

    # 2. Remove affected working rows for that employee in range
    dates = [d for d in domain.month_dates(r.year, r.month)
             if payload.start_date <= d <= payload.end_date]
    affected = (db.query(m.RosterAssignment)
                .filter(m.RosterAssignment.roster_id == roster_id,
                        m.RosterAssignment.employee_id == emp.id,
                        m.RosterAssignment.assignment_status == "working",
                        m.RosterAssignment.work_date.in_(dates)).all())
    for row in affected:
        db.delete(row)

    # 3. Add chosen replacements
    for rep in payload.replacements:
        db.add(m.RosterAssignment(
            roster_id=roster_id, employee_id=rep["employee_id"],
            brand_id=rep["brand_id"], process_id=rep["process_id"],
            work_date=rep["work_date"], assignment_status="working"))

    db.flush()
    issues = validator.validate_roster(db, r)
    critical = [i for i in issues if i["severity"] == "critical"]
    domain.audit(db, user.id, "roster.apply_change", "roster", roster_id,
                 {"employee_id": emp.id, "change_type": payload.change_type,
                  "removed": len(affected), "added": len(payload.replacements),
                  "critical_after": len(critical)})
    db.commit()
    return {"ok": True, "removed": len(affected), "added": len(payload.replacements),
            "critical_issues_after": len(critical),
            "issues": [{**i, "date": i["date"].isoformat() if i["date"] else None}
                       for i in issues[:20]]}


# ---------------- Conflicts ----------------
@router.get("/conflicts")
def list_conflicts(roster_id: int | None = None, severity: str | None = None,
                   brand_id: int | None = None, process_id: int | None = None,
                   employee_id: int | None = None, status: str | None = None,
                   db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    q = db.query(m.Conflict)
    if roster_id is not None:
        q = q.filter(m.Conflict.roster_id == roster_id)
    if severity:
        q = q.filter(m.Conflict.severity == severity)
    if brand_id is not None:
        q = q.filter(m.Conflict.brand_id == brand_id)
    if process_id is not None:
        q = q.filter(m.Conflict.process_id == process_id)
    if employee_id is not None:
        q = q.filter(m.Conflict.employee_id == employee_id)
    if status:
        q = q.filter(m.Conflict.resolution_status == status)
    rows = q.order_by(m.Conflict.conflict_date).all()
    employees = {e.id: e.full_name for e in db.query(m.Employee).all()}
    brands = {b.id: b.brand_name for b in db.query(m.Brand).all()}
    processes = {p.id: p.process_code for p in db.query(m.Process).all()}
    return [{
        "id": c.id, "roster_id": c.roster_id, "employee_id": c.employee_id,
        "employee_name": employees.get(c.employee_id) if c.employee_id else None,
        "brand_id": c.brand_id, "brand_name": brands.get(c.brand_id) if c.brand_id else None,
        "process_id": c.process_id, "process_code": processes.get(c.process_id) if c.process_id else None,
        "conflict_date": c.conflict_date, "conflict_type": c.conflict_type,
        "severity": c.severity, "description": c.description,
        "suggested_resolution": c.suggested_resolution,
        "resolution_status": c.resolution_status,
    } for c in rows]


@router.post("/conflicts/{conflict_id}/resolve")
def resolve_conflict(conflict_id: int, db: Session = Depends(get_db),
                     user: m.User = Depends(mgr)):
    c = db.get(m.Conflict, conflict_id)
    if not c:
        raise HTTPException(404, "Conflict not found")
    c.resolution_status = "resolved"
    domain.audit(db, user.id, "conflict.resolve", "conflict", c.id, {})
    db.commit()
    return {"id": c.id, "resolution_status": "resolved"}


# ---------------- Export ----------------
@router.get("/rosters/{roster_id}/export")
def export_roster(roster_id: int, format: str = Query("csv", pattern="^(csv|xlsx)$"),
                  db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    r = db.get(m.Roster, roster_id)
    if not r:
        raise HTTPException(404, "Roster not found")
    rows = (db.query(m.RosterAssignment)
            .filter(m.RosterAssignment.roster_id == roster_id)
            .order_by(m.RosterAssignment.work_date, m.RosterAssignment.employee_id).all())
    employees = {e.id: e.full_name for e in db.query(m.Employee).all()}
    brands = {b.id: b.brand_name for b in db.query(m.Brand).all()}
    processes = {p.id: p.process_code for p in db.query(m.Process).all()}
    header = ["Date", "Employee", "Brand", "Process", "Status", "Locked"]
    data = [[a.work_date.isoformat(), employees.get(a.employee_id, ""),
             brands.get(a.brand_id, "") if a.brand_id else "",
             processes.get(a.process_id, "") if a.process_id else "",
             a.assignment_status, "yes" if a.is_locked else "no"] for a in rows]
    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(header)
        w.writerows(data)
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=roster_{roster_id}.csv"})
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Roster"
    ws.append(header)
    for row in data:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename=roster_{roster_id}.xlsx"})


# ---------------- Audit ----------------
@router.get("/audit-logs")
def list_audit(limit: int = 100, db: Session = Depends(get_db),
               user: m.User = Depends(mgr)):
    rows = db.query(m.AuditLog).order_by(m.AuditLog.created_at.desc()).limit(limit).all()
    users = {u.id: u.email for u in db.query(m.User).all()}
    return [{"id": a.id, "user": users.get(a.user_id), "action": a.action,
             "entity_type": a.entity_type, "entity_id": a.entity_id,
             "details": a.details, "created_at": a.created_at} for a in rows]


# ---------------- Cell-level edit, roster conflicts, audit ----------------
from pydantic import BaseModel  # noqa: E402


class RowEditIn(BaseModel):
    assignment_status: str | None = None
    lock: bool | None = None
    employee_id: int | None = None


@router.patch("/rosters/{roster_id}/assignments/{assignment_id}")
def patch_roster_row(roster_id: int, assignment_id: int, payload: RowEditIn,
                     db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    """Cell-level manual edit: change status, lock, or reassign an employee.
    Revalidates the roster immediately and returns the new validation summary."""
    r = db.get(m.Roster, roster_id)
    if not r:
        raise HTTPException(404, "Roster not found")
    if r.status == "published":
        raise HTTPException(409, "Published rosters are read-only")
    row = db.get(m.RosterAssignment, assignment_id)
    if not row or row.roster_id != roster_id:
        raise HTTPException(404, "Roster assignment not found in this roster")

    changes = {}
    if payload.assignment_status is not None:
        allowed = {"working", "weekly_off", "leave", "holiday", "unavailable"}
        if payload.assignment_status not in allowed:
            raise HTTPException(422, f"assignment_status must be one of {sorted(allowed)}")
        if payload.assignment_status != row.assignment_status:
            changes["status"] = [row.assignment_status, payload.assignment_status]
            row.assignment_status = payload.assignment_status
    if payload.lock is not None and payload.lock != row.is_locked:
        row.is_locked = payload.lock
        changes["locked"] = payload.lock
    if payload.employee_id is not None and payload.employee_id != row.employee_id:
        clash = (db.query(m.RosterAssignment)
                 .filter(m.RosterAssignment.roster_id == roster_id,
                         m.RosterAssignment.employee_id == payload.employee_id,
                         m.RosterAssignment.work_date == row.work_date)
                 .first())
        if clash:
            raise HTTPException(
                409, "Target employee already has a roster row on this date")
        emp = db.get(m.Employee, payload.employee_id)
        if not emp:
            raise HTTPException(404, "Target employee not found")
        if emp.employment_status != "active":
            raise HTTPException(409, "Target employee is not active")
        changes["employee"] = [row.employee_id, payload.employee_id]
        row.employee_id = payload.employee_id
        row.assignment_status = "working"
    if not changes:
        raise HTTPException(422, "No changes supplied")

    db.flush()
    validation = _validate_and_persist(db, r)
    domain.audit(db, user.id, "roster.manual_edit", "roster", roster_id,
                 {"assignment_id": assignment_id, **changes})
    db.commit()
    row_out = db.get(m.RosterAssignment, assignment_id)
    return {"ok": True, "changes": changes, "validation": validation,
            "assignment": {
                "id": row_out.id, "employee_id": row_out.employee_id,
                "brand_id": row_out.brand_id, "process_id": row_out.process_id,
                "work_date": row_out.work_date,
                "assignment_status": row_out.assignment_status,
                "is_locked": row_out.is_locked}}


@router.get("/rosters/{roster_id}/conflicts")
def roster_conflicts(roster_id: int, db: Session = Depends(get_db),
                     user: m.User = Depends(get_current_user)):
    if not db.get(m.Roster, roster_id):
        raise HTTPException(404, "Roster not found")
    rows = (db.query(m.Conflict).filter(m.Conflict.roster_id == roster_id)
            .order_by(m.Conflict.severity, m.Conflict.conflict_date).all())
    employees = {e.id: e.full_name for e in db.query(m.Employee).all()}
    brands = {b.id: b.brand_name for b in db.query(m.Brand).all()}
    processes = {p.id: p.process_name for p in db.query(m.Process).all()}
    return [{
        "id": c.id, "roster_id": c.roster_id, "employee_id": c.employee_id,
        "employee_name": employees.get(c.employee_id) if c.employee_id else None,
        "brand_id": c.brand_id, "brand_name": brands.get(c.brand_id),
        "process_id": c.process_id, "process_name": processes.get(c.process_id),
        "conflict_date": c.conflict_date, "conflict_type": c.conflict_type,
        "severity": c.severity, "description": c.description,
        "suggested_resolution": c.suggested_resolution,
        "resolution_status": c.resolution_status,
    } for c in rows]


@router.get("/rosters/{roster_id}/audit")
def roster_audit(roster_id: int, limit: int = 100,
                 db: Session = Depends(get_db),
                 user: m.User = Depends(get_current_user)):
    if not db.get(m.Roster, roster_id):
        raise HTTPException(404, "Roster not found")
    rows = (db.query(m.AuditLog)
            .filter(m.AuditLog.entity_type == "roster",
                    m.AuditLog.entity_id == roster_id)
            .order_by(m.AuditLog.id.desc()).limit(limit).all())
    users = {u.id: u.email for u in db.query(m.User).all()}
    return [{
        "id": a.id, "user": users.get(a.user_id), "action": a.action,
        "entity_type": a.entity_type, "entity_id": a.entity_id,
        "entity_name": f"roster #{a.entity_id}",
        "details": a.details, "created_at": a.created_at,
    } for a in rows]


@router.post("/conflicts/revalidate")
def revalidate_all(db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    """Re-run the independent validator across all live rosters and refresh
    persisted conflicts. Returns counts so the UI can show a real result."""
    rosters = (db.query(m.Roster)
               .filter(m.Roster.status != "archived")
               .order_by(m.Roster.id.desc()).all())
    total = 0
    critical = 0
    for r in rosters:
        result = _validate_and_persist(db, r)
        total += len(result["issues"])
        critical += result["summary"]["critical"]
    domain.audit(db, user.id, "conflict.revalidate", "roster", None,
                 {"rosters": len(rosters), "issues": total})
    db.commit()
    return {"affected_rosters": len(rosters), "conflicts": total,
            "critical": critical}
