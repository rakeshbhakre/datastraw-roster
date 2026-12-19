"""Organisation APIs: employees, pods, brands, processes, assignments."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import domain, models as m
from ..auth import get_current_user, require_role
from ..database import get_db
from ..schemas import AssignmentIn, BrandIn, EmployeeIn, EmployeeUpdate, PodIn, ProcessIn

router = APIRouter(tags=["organisation"])
mgr = require_role("admin", "manager")


def _page(q, skip: int, limit: int):
    return q.offset(skip).limit(limit).all()


# ---------------- Employees ----------------
@router.get("/employees")
def list_employees(skip: int = 0, limit: int = 100, pod_id: int | None = None,
                   status: str | None = None, search: str | None = None,
                   db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    q = db.query(m.Employee)
    if pod_id is not None:
        q = q.filter(m.Employee.pod_id == pod_id)
    if status:
        q = q.filter(m.Employee.employment_status == status)
    if search:
        q = q.filter(m.Employee.full_name.ilike(f"%{search}%") |
                     m.Employee.employee_code.ilike(f"%{search}%"))
    total = q.count()
    rows = _page(q, skip, limit)
    return {"total": total, "items": [{
        "id": e.id, "employee_code": e.employee_code, "full_name": e.full_name,
        "email": e.email, "phone": e.phone, "pod_id": e.pod_id,
        "employment_status": e.employment_status, "joining_date": e.joining_date,
        "max_daily_workload": e.max_daily_workload,
        "max_weekly_workload": e.max_weekly_workload,
        "preferred_weekly_off": e.preferred_weekly_off,
    } for e in rows]}


@router.post("/employees", status_code=201)
def create_employee(payload: EmployeeIn, db: Session = Depends(get_db),
                    user: m.User = Depends(mgr)):
    if db.query(m.Employee).filter(m.Employee.employee_code == payload.employee_code).first():
        raise HTTPException(409, "employee_code already exists")
    e = m.Employee(**payload.model_dump())
    db.add(e)
    db.flush()
    domain.audit(db, user.id, "employee.create", "employee", e.id,
                 {"employee_code": e.employee_code})
    db.commit()
    db.refresh(e)
    return {"id": e.id, "employee_code": e.employee_code, "full_name": e.full_name}


@router.get("/employees/{employee_id}")
def get_employee(employee_id: int, db: Session = Depends(get_db),
                 user: m.User = Depends(get_current_user)):
    e = db.get(m.Employee, employee_id)
    if not e:
        raise HTTPException(404, "Employee not found")
    assignments = db.query(m.Assignment).filter(m.Assignment.employee_id == employee_id).all()
    leaves = db.query(m.Leave).filter(m.Leave.employee_id == employee_id).order_by(m.Leave.start_date.desc()).limit(20).all()
    offs = db.query(m.WeeklyOff).filter(m.WeeklyOff.employee_id == employee_id).all()
    return {
        "id": e.id, "employee_code": e.employee_code, "full_name": e.full_name,
        "email": e.email, "phone": e.phone, "pod_id": e.pod_id,
        "employment_status": e.employment_status, "joining_date": e.joining_date,
        "max_daily_workload": e.max_daily_workload,
        "max_weekly_workload": e.max_weekly_workload,
        "preferred_weekly_off": e.preferred_weekly_off,
        "assignments": [{"id": a.id, "brand_id": a.brand_id, "process_id": a.process_id,
                         "effective_from": a.effective_from, "effective_until": a.effective_until,
                         "allocation_percentage": a.allocation_percentage,
                         "priority": a.priority, "is_primary": a.is_primary,
                         "status": a.status} for a in assignments],
        "leaves": [{"id": l.id, "start_date": l.start_date, "end_date": l.end_date,
                    "leave_type": l.leave_type, "status": l.status, "reason": l.reason}
                   for l in leaves],
        "weekly_offs": [{"id": o.id, "day_of_week": o.day_of_week, "is_fixed": o.is_fixed,
                         "effective_from": o.effective_from, "effective_until": o.effective_until}
                        for o in offs],
    }


@router.put("/employees/{employee_id}")
def update_employee(employee_id: int, payload: EmployeeUpdate,
                    db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    e = db.get(m.Employee, employee_id)
    if not e:
        raise HTTPException(404, "Employee not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(e, k, v)
    domain.audit(db, user.id, "employee.update", "employee", e.id,
                 payload.model_dump(exclude_unset=True, mode="json"))
    db.commit()
    return {"id": e.id, "full_name": e.full_name}


@router.delete("/employees/{employee_id}")
def archive_employee(employee_id: int, db: Session = Depends(get_db),
                     user: m.User = Depends(mgr)):
    e = db.get(m.Employee, employee_id)
    if not e:
        raise HTTPException(404, "Employee not found")
    e.employment_status = "archived"
    domain.audit(db, user.id, "employee.archive", "employee", e.id, {})
    db.commit()
    return {"id": e.id, "employment_status": "archived"}


# ---------------- Pods ----------------
@router.get("/pods")
def list_pods(db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    rows = db.query(m.Pod).all()
    out = []
    for p in rows:
        lead = db.get(m.Employee, p.pod_lead_employee_id) if p.pod_lead_employee_id else None
        out.append({"id": p.id, "pod_name": p.pod_name,
                    "pod_lead_employee_id": p.pod_lead_employee_id,
                    "pod_lead_name": lead.full_name if lead else None,
                    "description": p.description, "status": p.status,
                    "member_count": db.query(m.Employee).filter(
                        m.Employee.pod_id == p.id,
                        m.Employee.employment_status == "active").count()})
    return out


@router.post("/pods", status_code=201)
def create_pod(payload: PodIn, db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    p = m.Pod(**payload.model_dump())
    db.add(p)
    db.flush()
    domain.audit(db, user.id, "pod.create", "pod", p.id, {"pod_name": p.pod_name})
    db.commit()
    return {"id": p.id, "pod_name": p.pod_name}


@router.put("/pods/{pod_id}")
def update_pod(pod_id: int, payload: PodIn, db: Session = Depends(get_db),
               user: m.User = Depends(mgr)):
    p = db.get(m.Pod, pod_id)
    if not p:
        raise HTTPException(404, "Pod not found")
    for k, v in payload.model_dump().items():
        setattr(p, k, v)
    domain.audit(db, user.id, "pod.update", "pod", p.id, {})
    db.commit()
    return {"id": p.id, "pod_name": p.pod_name}


# ---------------- Brands ----------------
@router.get("/brands")
def list_brands(db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    rows = db.query(m.Brand).all()
    out = []
    for b in rows:
        assignments = db.query(m.Assignment).filter(
            m.Assignment.brand_id == b.id, m.Assignment.status == "active").all()
        emp_ids = {a.employee_id for a in assignments}
        proc_ids = {a.process_id for a in assignments}
        process_names = [p.process_name for p in db.query(m.Process).filter(
            m.Process.id.in_(proc_ids)).all()] if proc_ids else []
        cal = (db.query(m.OperatingCalendar)
               .filter(m.OperatingCalendar.brand_id == b.id,
                       m.OperatingCalendar.process_id.is_(None),
                       m.OperatingCalendar.status == "active")
               .order_by(m.OperatingCalendar.id.desc()).first())
        cov_rows = db.query(m.CoverageRequirement).filter(
            m.CoverageRequirement.brand_id == b.id,
            m.CoverageRequirement.status == "active").all()
        out.append({"id": b.id, "brand_name": b.brand_name, "brand_code": b.brand_code,
                    "description": b.description, "status": b.status,
                    "employee_count": len(emp_ids),
                    "assignment_count": len(emp_ids),
                    "process_names": process_names,
                    "calendar_rule": cal.operating_rule if cal else None,
                    "total_min_staff": sum(c.minimum_staff for c in cov_rows) or None})
    return out


@router.post("/brands", status_code=201)
def create_brand(payload: BrandIn, db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    if db.query(m.Brand).filter(m.Brand.brand_code == payload.brand_code).first():
        raise HTTPException(409, "brand_code already exists")
    b = m.Brand(**payload.model_dump())
    db.add(b)
    db.flush()
    domain.audit(db, user.id, "brand.create", "brand", b.id, {"brand_code": b.brand_code})
    db.commit()
    return {"id": b.id, "brand_name": b.brand_name}


@router.put("/brands/{brand_id}")
def update_brand(brand_id: int, payload: BrandIn, db: Session = Depends(get_db),
                 user: m.User = Depends(mgr)):
    b = db.get(m.Brand, brand_id)
    if not b:
        raise HTTPException(404, "Brand not found")
    for k, v in payload.model_dump().items():
        setattr(b, k, v)
    domain.audit(db, user.id, "brand.update", "brand", b.id, {})
    db.commit()
    return {"id": b.id, "brand_name": b.brand_name}


# ---------------- Processes ----------------
@router.get("/processes")
def list_processes(db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    out = []
    for p in db.query(m.Process).all():
        assignments = db.query(m.Assignment).filter(
            m.Assignment.process_id == p.id, m.Assignment.status == "active").all()
        brand_ids = {a.brand_id for a in assignments}
        emp_ids = {a.employee_id for a in assignments}
        out.append({"id": p.id, "process_name": p.process_name,
                    "process_code": p.process_code,
                    "description": p.description, "status": p.status,
                    "brand_count": len(brand_ids),
                    "assigned_employee_count": len(emp_ids)})
    return out


@router.post("/processes", status_code=201)
def create_process(payload: ProcessIn, db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    if db.query(m.Process).filter(m.Process.process_code == payload.process_code).first():
        raise HTTPException(409, "process_code already exists")
    p = m.Process(**payload.model_dump())
    db.add(p)
    db.flush()
    domain.audit(db, user.id, "process.create", "process", p.id, {"process_code": p.process_code})
    db.commit()
    return {"id": p.id, "process_name": p.process_name}


@router.put("/processes/{process_id}")
def update_process(process_id: int, payload: ProcessIn, db: Session = Depends(get_db),
                   user: m.User = Depends(mgr)):
    p = db.get(m.Process, process_id)
    if not p:
        raise HTTPException(404, "Process not found")
    for k, v in payload.model_dump().items():
        setattr(p, k, v)
    domain.audit(db, user.id, "process.update", "process", p.id, {})
    db.commit()
    return {"id": p.id, "process_name": p.process_name}


# ---------------- Assignments ----------------
@router.get("/assignments")
def list_assignments(employee_id: int | None = None, brand_id: int | None = None,
                     process_id: int | None = None, status: str | None = None,
                     pod_id: int | None = None, search: str | None = None,
                     db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    q = db.query(m.Assignment)
    if employee_id is not None:
        q = q.filter(m.Assignment.employee_id == employee_id)
    if brand_id is not None:
        q = q.filter(m.Assignment.brand_id == brand_id)
    if process_id is not None:
        q = q.filter(m.Assignment.process_id == process_id)
    if status:
        q = q.filter(m.Assignment.status == status)
    if pod_id is not None:
        q = q.join(m.Employee, m.Employee.id == m.Assignment.employee_id).filter(
            m.Employee.pod_id == pod_id)
    if search:
        q = q.join(m.Employee, m.Employee.id == m.Assignment.employee_id).filter(
            or_(m.Employee.full_name.ilike(f"%{search}%"),
                m.Employee.employee_code.ilike(f"%{search}%")))
    rows = q.all()
    out = []
    for a in rows:
        emp = db.get(m.Employee, a.employee_id)
        br = db.get(m.Brand, a.brand_id)
        pr = db.get(m.Process, a.process_id)
        out.append({"id": a.id, "employee_id": a.employee_id,
                    "employee_name": emp.full_name if emp else None,
                    "brand_id": a.brand_id, "brand_name": br.brand_name if br else None,
                    "process_id": a.process_id, "process_code": pr.process_code if pr else None,
                    "effective_from": a.effective_from, "effective_until": a.effective_until,
                    "allocation_percentage": a.allocation_percentage, "priority": a.priority,
                    "is_primary": a.is_primary, "status": a.status})
    return out


@router.post("/assignments", status_code=201)
def create_assignment(payload: AssignmentIn, db: Session = Depends(get_db),
                      user: m.User = Depends(mgr)):
    a = m.Assignment(**payload.model_dump())
    db.add(a)
    db.flush()
    domain.audit(db, user.id, "assignment.create", "assignment", a.id,
                 payload.model_dump(mode="json"))
    db.commit()
    return {"id": a.id}


@router.put("/assignments/{assignment_id}")
def update_assignment(assignment_id: int, payload: AssignmentIn,
                      db: Session = Depends(get_db), user: m.User = Depends(mgr)):
    a = db.get(m.Assignment, assignment_id)
    if not a:
        raise HTTPException(404, "Assignment not found")
    for k, v in payload.model_dump().items():
        setattr(a, k, v)
    domain.audit(db, user.id, "assignment.update", "assignment", a.id, {})
    db.commit()
    return {"id": a.id}


@router.delete("/assignments/{assignment_id}")
def delete_assignment(assignment_id: int, db: Session = Depends(get_db),
                      user: m.User = Depends(mgr)):
    a = db.get(m.Assignment, assignment_id)
    if not a:
        raise HTTPException(404, "Assignment not found")
    db.delete(a)
    domain.audit(db, user.id, "assignment.delete", "assignment", assignment_id, {})
    db.commit()
    return {"id": assignment_id, "deleted": True}
