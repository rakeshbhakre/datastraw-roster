"""Availability APIs: calendars, coverage, availability, weekly offs,
leaves (+approve/reject), comp-offs (+consume), public holidays."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import domain, models as m
from ..auth import get_current_user, require_role
from ..database import get_db
from ..schemas import (AvailabilityIn, CalendarIn, CompOffIn, CoverageIn,
                       HolidayIn, LeaveIn, WeeklyOffIn)

router = APIRouter(tags=["availability"])
mgr = require_role("admin", "manager")


def _dump(row, fields):
    return {f: getattr(row, f) for f in fields}


# ---------------- Calendars ----------------
@router.get("/calendars")
def list_calendars(brand_id: int | None = None, db: Session = Depends(get_db),
                   user: m.User = Depends(get_current_user)):
    q = db.query(m.OperatingCalendar)
    if brand_id is not None:
        q = q.filter(m.OperatingCalendar.brand_id == brand_id)
    brands = {b.id: b.brand_name for b in db.query(m.Brand).all()}
    procs = {p.id: p.process_name for p in db.query(m.Process).all()}
    return [{**_dump(c, ["id", "brand_id", "process_id", "calendar_name", "operating_rule",
                        "custom_off_weekdays", "timezone", "effective_from",
                        "effective_until", "status"]),
             "brand_name": brands.get(c.brand_id),
             "process": procs.get(c.process_id) if c.process_id else None}
            for c in q.all()]


@router.post("/calendars", status_code=201)
def create_calendar(payload: CalendarIn, db: Session = Depends(get_db),
                    user: m.User = Depends(mgr)):
    c = m.OperatingCalendar(**payload.model_dump())
    db.add(c)
    db.flush()
    domain.audit(db, user.id, "calendar.create", "calendar", c.id, {})
    db.commit()
    return {"id": c.id}


@router.put("/calendars/{calendar_id}")
def update_calendar(calendar_id: int, payload: CalendarIn, db: Session = Depends(get_db),
                    user: m.User = Depends(mgr)):
    c = db.get(m.OperatingCalendar, calendar_id)
    if not c:
        raise HTTPException(404, "Calendar not found")
    for k, v in payload.model_dump().items():
        setattr(c, k, v)
    domain.audit(db, user.id, "calendar.update", "calendar", c.id, {})
    db.commit()
    return {"id": c.id}


# ---------------- Coverage ----------------
@router.get("/coverage")
def list_coverage(brand_id: int | None = None, process_id: int | None = None,
                  db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    q = db.query(m.CoverageRequirement)
    if brand_id is not None:
        q = q.filter(m.CoverageRequirement.brand_id == brand_id)
    if process_id is not None:
        q = q.filter(m.CoverageRequirement.process_id == process_id)
    brands = {b.id: b.brand_name for b in db.query(m.Brand).all()}
    procs = {p.id: p.process_name for p in db.query(m.Process).all()}
    return [{**_dump(c, ["id", "brand_id", "process_id", "day_of_week", "specific_date",
                        "minimum_staff", "maximum_staff", "required_workload",
                        "effective_from", "effective_until", "priority", "status"]),
             "brand_name": brands.get(c.brand_id),
             "process_name": procs.get(c.process_id)}
            for c in q.all()]


@router.post("/coverage", status_code=201)
def create_coverage(payload: CoverageIn, db: Session = Depends(get_db),
                    user: m.User = Depends(mgr)):
    c = m.CoverageRequirement(**payload.model_dump())
    db.add(c)
    db.flush()
    domain.audit(db, user.id, "coverage.create", "coverage", c.id, {})
    db.commit()
    return {"id": c.id}


@router.put("/coverage/{coverage_id}")
def update_coverage(coverage_id: int, payload: CoverageIn, db: Session = Depends(get_db),
                    user: m.User = Depends(mgr)):
    c = db.get(m.CoverageRequirement, coverage_id)
    if not c:
        raise HTTPException(404, "Coverage requirement not found")
    for k, v in payload.model_dump().items():
        setattr(c, k, v)
    domain.audit(db, user.id, "coverage.update", "coverage", c.id, {})
    db.commit()
    return {"id": c.id}


# ---------------- Availability ----------------
@router.get("/availability")
def list_availability(employee_id: int | None = None, db: Session = Depends(get_db),
                      user: m.User = Depends(get_current_user)):
    q = db.query(m.Availability)
    if employee_id is not None:
        q = q.filter(m.Availability.employee_id == employee_id)
    return [_dump(a, ["id", "employee_id", "date", "availability_status",
                     "start_time", "end_time", "reason"]) for a in q.all()]


@router.post("/availability", status_code=201)
def upsert_availability(payload: AvailabilityIn, db: Session = Depends(get_db),
                        user: m.User = Depends(mgr)):
    existing = (db.query(m.Availability)
                .filter(m.Availability.employee_id == payload.employee_id,
                        m.Availability.date == payload.date).first())
    if existing:
        for k, v in payload.model_dump().items():
            setattr(existing, k, v)
        db.flush()
        domain.audit(db, user.id, "availability.update", "availability", existing.id, {})
        db.commit()
        return {"id": existing.id}
    a = m.Availability(**payload.model_dump())
    db.add(a)
    db.flush()
    domain.audit(db, user.id, "availability.create", "availability", a.id, {})
    db.commit()
    return {"id": a.id}


# ---------------- Weekly offs ----------------
@router.get("/weekly-offs")
def list_weekly_offs(employee_id: int | None = None, db: Session = Depends(get_db),
                     user: m.User = Depends(get_current_user)):
    q = db.query(m.WeeklyOff)
    if employee_id is not None:
        q = q.filter(m.WeeklyOff.employee_id == employee_id)
    return [_dump(o, ["id", "employee_id", "day_of_week", "effective_from",
                     "effective_until", "is_fixed", "priority"]) for o in q.all()]


@router.post("/weekly-offs", status_code=201)
def create_weekly_off(payload: WeeklyOffIn, db: Session = Depends(get_db),
                      user: m.User = Depends(mgr)):
    o = m.WeeklyOff(**payload.model_dump())
    db.add(o)
    db.flush()
    domain.audit(db, user.id, "weekly_off.create", "weekly_off", o.id, {})
    db.commit()
    return {"id": o.id}


# ---------------- Leaves ----------------
@router.get("/leaves")
def list_leaves(employee_id: int | None = None, status: str | None = None,
                db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    q = db.query(m.Leave)
    if employee_id is not None:
        q = q.filter(m.Leave.employee_id == employee_id)
    if status:
        q = q.filter(m.Leave.status == status)
    rows = q.order_by(m.Leave.start_date.desc()).all()
    out = []
    users = {u.id: u.full_name or u.email for u in db.query(m.User).all()}
    for l in rows:
        emp = db.get(m.Employee, l.employee_id)
        out.append({"id": l.id, "employee_id": l.employee_id,
                    "employee_name": emp.full_name if emp else None,
                    "start_date": l.start_date, "end_date": l.end_date,
                    "leave_type": l.leave_type, "status": l.status,
                    "reason": l.reason, "approved_by": l.approved_by,
                    "approved_by_name": users.get(l.approved_by)})
    return out


@router.post("/leaves", status_code=201)
def create_leave(payload: LeaveIn, db: Session = Depends(get_db),
                 user: m.User = Depends(get_current_user)):
    if payload.end_date < payload.start_date:
        raise HTTPException(422, "end_date must be on/after start_date")
    l = m.Leave(**payload.model_dump(), status="pending")
    db.add(l)
    db.flush()
    domain.audit(db, user.id, "leave.create", "leave", l.id, {})
    db.commit()
    return {"id": l.id, "status": "pending"}


@router.put("/leaves/{leave_id}/approve")
def approve_leave(leave_id: int, db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    l = db.get(m.Leave, leave_id)
    if not l:
        raise HTTPException(404, "Leave not found")
    if l.status != "pending":
        raise HTTPException(409, f"Leave is already {l.status}")
    l.status = "approved"
    l.approved_by = user.id
    domain.audit(db, user.id, "leave.approve", "leave", l.id,
                 {"employee_id": l.employee_id})
    db.commit()
    return {"id": l.id, "status": "approved"}


@router.put("/leaves/{leave_id}/reject")
def reject_leave(leave_id: int, db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    l = db.get(m.Leave, leave_id)
    if not l:
        raise HTTPException(404, "Leave not found")
    if l.status != "pending":
        raise HTTPException(409, f"Leave is already {l.status}")
    l.status = "rejected"
    l.approved_by = user.id
    domain.audit(db, user.id, "leave.reject", "leave", l.id, {})
    db.commit()
    return {"id": l.id, "status": "rejected"}


# ---------------- Comp-offs ----------------
@router.get("/comp-offs")
def list_comp_offs(employee_id: int | None = None, db: Session = Depends(get_db),
                   user: m.User = Depends(get_current_user)):
    q = db.query(m.CompOff)
    if employee_id is not None:
        q = q.filter(m.CompOff.employee_id == employee_id)
    return [_dump(c, ["id", "employee_id", "earned_date", "available_date",
                     "expiry_date", "status", "approved_by", "consumed_leave_id"])
            for c in q.all()]


@router.post("/comp-offs", status_code=201)
def create_comp_off(payload: CompOffIn, db: Session = Depends(get_db),
                    user: m.User = Depends(mgr)):
    c = m.CompOff(**payload.model_dump())
    db.add(c)
    db.flush()
    domain.audit(db, user.id, "comp_off.create", "comp_off", c.id, {})
    db.commit()
    return {"id": c.id}


@router.post("/comp-offs/{comp_off_id}/consume")
def consume_comp_off(comp_off_id: int, db: Session = Depends(get_db),
                     user: m.User = Depends(mgr)):
    """Consume an available comp-off → creates an approved leave on available_date.
    Transactional: comp-off flips to consumed exactly once."""
    c = db.get(m.CompOff, comp_off_id)
    if not c:
        raise HTTPException(404, "Comp-off not found")
    if c.status != "available":
        raise HTTPException(409, f"Comp-off is {c.status}; only available comp-offs can be consumed")
    if c.expiry_date and c.available_date > c.expiry_date:
        raise HTTPException(409, "Comp-off expired before its available date")
    leave = m.Leave(employee_id=c.employee_id, start_date=c.available_date,
                    end_date=c.available_date, leave_type="comp_off",
                    status="approved", reason="Comp-off consumption", approved_by=user.id)
    db.add(leave)
    db.flush()
    c.status = "consumed"
    c.consumed_leave_id = leave.id
    domain.audit(db, user.id, "comp_off.consume", "comp_off", c.id,
                 {"leave_id": leave.id})
    db.commit()
    return {"id": c.id, "status": "consumed", "leave_id": leave.id}


# ---------------- Holidays ----------------
@router.get("/holidays")
def list_holidays(db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    rows = db.query(m.PublicHoliday).order_by(m.PublicHoliday.holiday_date).all()
    return [_dump(h, ["id", "holiday_name", "holiday_date", "region", "brand_id",
                     "description"]) for h in rows]


@router.post("/holidays", status_code=201)
def create_holiday(payload: HolidayIn, db: Session = Depends(get_db),
                   user: m.User = Depends(mgr)):
    h = m.PublicHoliday(**payload.model_dump())
    db.add(h)
    db.flush()
    domain.audit(db, user.id, "holiday.create", "holiday", h.id, {})
    db.commit()
    return {"id": h.id}


@router.delete("/holidays/{holiday_id}")
def delete_holiday(holiday_id: int, db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    h = db.get(m.PublicHoliday, holiday_id)
    if not h:
        raise HTTPException(404, "Holiday not found")
    db.delete(h)
    domain.audit(db, user.id, "holiday.delete", "holiday", holiday_id, {})
    db.commit()
    return {"id": holiday_id, "deleted": True}
