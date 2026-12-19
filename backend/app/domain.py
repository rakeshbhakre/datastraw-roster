"""Shared business-rule helpers: calendar resolution, coverage resolution,
availability/leave/off lookups. Used identically by scheduler, validator
and impact analysis so all three agree on the rules.

Performance: `Rules` preloads the (small) rule tables once and answers all
queries in memory — essential for the validator, which checks ~1,000+ roster
rows. The module-level functions delegate to a fresh `Rules` so there is
exactly ONE implementation of every rule.
"""
from __future__ import annotations

import calendar as _cal
from datetime import date, timedelta

from sqlalchemy.orm import Session

from . import models as m


def month_dates(year: int, month: int) -> list[date]:
    last = _cal.monthrange(year, month)[1]
    return [date(year, month, d) for d in range(1, last + 1)]


def _covers(eff_from: date, eff_until: date | None, d: date) -> bool:
    return eff_from <= d and (eff_until is None or d <= eff_until)


class Rules:
    """Preloaded business rules. Construct once per batch of checks."""

    def __init__(self, db: Session):
        self.db = db
        self._holidays = db.query(m.PublicHoliday).all()
        self._cals = (db.query(m.OperatingCalendar)
                      .filter(m.OperatingCalendar.status == "active").all())
        self._covs = (db.query(m.CoverageRequirement)
                      .filter(m.CoverageRequirement.status == "active").all())
        self._asgs = (db.query(m.Assignment)
                      .filter(m.Assignment.status == "active").all())
        self._leaves = (db.query(m.Leave)
                        .filter(m.Leave.status == "approved").all())
        self._pending = (db.query(m.Leave)
                         .filter(m.Leave.status == "pending").all())
        self._avail = db.query(m.Availability).all()
        self._offs = db.query(m.WeeklyOff).all()
        # in-memory indexes
        self._hol_by_brand: dict[int | None, list] = {}
        for h in self._holidays:
            self._hol_by_brand.setdefault(h.brand_id, []).append(h)
        self._cal_by_brand: dict[int, list] = {}
        for c in self._cals:
            self._cal_by_brand.setdefault(c.brand_id, []).append(c)
        self._cov_by_bp: dict[tuple[int, int], list] = {}
        for c in self._covs:
            self._cov_by_bp.setdefault((c.brand_id, c.process_id), []).append(c)
        self._asg_by_bp: dict[tuple[int, int], list] = {}
        for a in self._asgs:
            self._asg_by_bp.setdefault((a.brand_id, a.process_id), []).append(a)
        self._leave_by_emp: dict[int, list] = {}
        for lv in self._leaves:
            self._leave_by_emp.setdefault(lv.employee_id, []).append(lv)
        self._pending_by_emp: dict[int, list] = {}
        for lv in self._pending:
            self._pending_by_emp.setdefault(lv.employee_id, []).append(lv)
        self._avail_by_emp: dict[int, list] = {}
        for av in self._avail:
            self._avail_by_emp.setdefault(av.employee_id, []).append(av)
        self._off_by_emp: dict[int, list] = {}
        for o in self._offs:
            self._off_by_emp.setdefault(o.employee_id, []).append(o)

    # ---- holidays ----
    def holidays_for(self, brand_id: int, start: date, end: date) -> set[date]:
        out = set()
        for h in self._holidays:
            if h.brand_id is not None and h.brand_id != brand_id:
                continue
            if start <= h.holiday_date <= end:
                out.add(h.holiday_date)
        return out

    # ---- calendars ----
    def resolve_calendar(self, brand_id: int, process_id: int, d: date):
        """Process-specific calendar overrides the brand-level default."""
        covering = [c for c in self._cal_by_brand.get(brand_id, [])
                    if _covers(c.effective_from, c.effective_until, d)]
        specific = [c for c in covering if c.process_id == process_id]
        if specific:
            return specific[0]
        generic = [c for c in covering if c.process_id is None]
        return generic[0] if generic else None

    def is_operating(self, brand_id: int, process_id: int, d: date) -> bool:
        cal = self.resolve_calendar(brand_id, process_id, d)
        if cal is None:
            return True  # no calendar configured → assume operating
        rule = cal.operating_rule
        dow = d.weekday()  # 0=Mon..6=Sun
        if rule == "seven_day":
            return True
        if rule == "daily_except_holidays":
            return d not in self.holidays_for(brand_id, d, d)
        if rule == "sundays_holidays_off":
            return dow != 6 and d not in self.holidays_for(brand_id, d, d)
        if rule == "custom":
            return dow not in (cal.custom_off_weekdays or [])
        return True

    # ---- demand & coverage ----
    def has_demand(self, brand_id: int, process_id: int) -> bool:
        if self._cov_by_bp.get((brand_id, process_id)):
            return True
        return bool(self._asg_by_bp.get((brand_id, process_id)))

    def required_staff(self, brand_id: int, process_id: int, d: date) -> int:
        """Specific date > day-of-week > default(1) — but only for dates the
        pair is actually in scope for: a covering coverage rule, or an active
        assignment covering the date. Outside every effective window there is
        no demand (avoids phantom requirements for dates before go-live)."""
        if not self.is_operating(brand_id, process_id, d):
            return 0
        reqs = [r for r in self._cov_by_bp.get((brand_id, process_id), [])
                if _covers(r.effective_from, r.effective_until, d)]
        specific = [r for r in reqs if r.specific_date == d]
        if specific:
            return max(r.minimum_staff for r in specific)
        dow_reqs = [r for r in reqs
                    if r.day_of_week == d.weekday() and r.specific_date is None]
        if dow_reqs:
            return max(r.minimum_staff for r in dow_reqs)
        defaults = [r for r in reqs
                    if r.day_of_week is None and r.specific_date is None]
        if defaults:
            return max(r.minimum_staff for r in defaults)
        if reqs:
            # rules exist for this date but none match → no explicit minimum
            return 1
        # No covering rule: demand exists only if an assignment covers the date
        # (assignment-only pairs default to 1 on operating days).
        if any(_covers(a.effective_from, a.effective_until, d)
               for a in self._asg_by_bp.get((brand_id, process_id), [])):
            return 1
        return 0

    # ---- employee availability ----
    def employee_block_reason(self, employee: m.Employee, d: date) -> str | None:
        """Approved leave and fixed weekly offs are hard blocks; pending
        leave is NOT a block."""
        for lv in self._leave_by_emp.get(employee.id, []):
            if lv.start_date <= d <= lv.end_date:
                return "approved_leave"
        for av in self._avail_by_emp.get(employee.id, []):
            if av.date == d and av.availability_status == "unavailable":
                return "unavailable"
        for off in self._off_by_emp.get(employee.id, []):
            if (off.is_fixed and off.day_of_week == d.weekday()
                    and _covers(off.effective_from, off.effective_until, d)):
                return "weekly_off"
        return None

    def pending_leave_covers(self, employee_id: int, d: date) -> bool:
        return any(lv.start_date <= d <= lv.end_date
                   for lv in self._pending_by_emp.get(employee_id, []))

    # ---- assignments ----
    def active_assignments(self, d: date, brand_id: int | None = None,
                           process_id: int | None = None) -> list:
        out = []
        for a in self._asgs:
            if brand_id is not None and a.brand_id != brand_id:
                continue
            if process_id is not None and a.process_id != process_id:
                continue
            if _covers(a.effective_from, a.effective_until, d):
                out.append(a)
        return out

    def eligible_assignments(self, brand_id: int, process_id: int,
                             dates: list[date] | None = None) -> list:
        out, seen = [], set()
        for a in self._asg_by_bp.get((brand_id, process_id), []):
            if a.employee_id in seen:
                continue
            if dates and not any(_covers(a.effective_from, a.effective_until, d)
                                 for d in dates):
                continue
            seen.add(a.employee_id)
            out.append(a)
        return out


# ---------------- module-level API (delegates to Rules) ----------------

def holidays_for(db: Session, brand_id: int, start: date, end: date) -> set[date]:
    return Rules(db).holidays_for(brand_id, start, end)


def resolve_calendar(db: Session, brand_id: int, process_id: int, d: date):
    return Rules(db).resolve_calendar(brand_id, process_id, d)


def is_operating(db: Session, brand_id: int, process_id: int, d: date) -> bool:
    return Rules(db).is_operating(brand_id, process_id, d)


def has_demand(db: Session, brand_id: int, process_id: int) -> bool:
    return Rules(db).has_demand(brand_id, process_id)


def required_staff(db: Session, brand_id: int, process_id: int, d: date) -> int:
    return Rules(db).required_staff(brand_id, process_id, d)


def employee_block_reason(
    db: Session, employee: m.Employee, d: date
) -> str | None:
    return Rules(db).employee_block_reason(employee, d)


def active_assignments(db: Session, d: date, brand_id: int | None = None,
                       process_id: int | None = None):
    return Rules(db).active_assignments(d, brand_id, process_id)


def audit(db: Session, user_id: int | None, action: str, entity_type: str,
          entity_id: int | None, details: dict | None = None):
    db.add(m.AuditLog(user_id=user_id, action=action, entity_type=entity_type,
                      entity_id=entity_id, details=details or {}))


def eligible_employees(db: Session, brand_id: int, process_id: int,
                       dates: list[date] | None = None) -> list:
    """Active employees with an active assignment for this brand×process.
    When dates are given, the assignment's effective window must cover at
    least one of them. Returns Employee objects."""
    rules = Rules(db)
    emps = {e.id: e for e in db.query(m.Employee)
            .filter(m.Employee.employment_status == "active").all()}
    return [emps[a.employee_id]
            for a in rules.eligible_assignments(brand_id, process_id, dates)
            if a.employee_id in emps]
