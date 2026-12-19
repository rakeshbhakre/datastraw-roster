"""Constraint-based scheduling engine (Google OR-Tools CP-SAT).

Decision variable: x[e,b,p,d] = 1 iff employee e works brand b, process p on date d.
Variables are created ONLY for eligible tuples (active assignment + active
employee + operating day + not hard-blocked), keeping the model sparse.

Hard constraints H1-H12 and weighted soft objective — see docs/SCHEDULING_LOGIC.md.
Mandatory constraints are never sacrificed for the objective.

Performance: all rule data (calendars, coverage, leaves, offs, holidays,
assignments) is preloaded once per solve — no N+1 queries in the hot loop.
"""
from __future__ import annotations

from datetime import date, timedelta

from ortools.sat.python import cp_model
from sqlalchemy.orm import Session

from . import domain, models as m

# Configurable soft-constraint weights (single place to tune).
WEIGHTS = {
    "preferred_off_missed": 10,
    "workload_imbalance": 3,
    "zero_weekly_off": 5,
    "churn": 4,
    "consecutive_days": 2,
}


def _previous_roster(db: Session, year: int, month: int) -> m.Roster | None:
    return (
        db.query(m.Roster)
        .filter(m.Roster.year == year, m.Roster.month == month)
        .order_by(m.Roster.version.desc())
        .first()
    )


class _Rules:
    """Preloaded rule data for one solve. Mirrors domain.py logic in memory."""

    def __init__(self, db: Session):
        self.calendars = db.query(m.OperatingCalendar).filter(
            m.OperatingCalendar.status == "active").all()
        self.coverage = db.query(m.CoverageRequirement).filter(
            m.CoverageRequirement.status == "active").all()
        self.holidays = db.query(m.PublicHoliday).all()
        self.assignments = db.query(m.Assignment).filter(
            m.Assignment.status == "active").all()
        self.leaves = db.query(m.Leave).filter(m.Leave.status == "approved").all()
        self.availability = db.query(m.Availability).all()
        self.weekly_offs = db.query(m.WeeklyOff).all()

        self._cov_by_pair: dict[tuple[int, int], list] = {}
        for c in self.coverage:
            self._cov_by_pair.setdefault((c.brand_id, c.process_id), []).append(c)
        self._asg_by_pair: dict[tuple[int, int], list] = {}
        for a in self.assignments:
            self._asg_by_pair.setdefault((a.brand_id, a.process_id), []).append(a)
        self._leave_dates: dict[int, set[date]] = {}
        for l in self.leaves:
            d = l.start_date
            while d <= l.end_date:
                self._leave_dates.setdefault(l.employee_id, set()).add(d)
                d += timedelta(days=1)
        self._unavail: dict[int, set[date]] = {}
        for a in self.availability:
            if a.availability_status == "unavailable":
                self._unavail.setdefault(a.employee_id, set()).add(a.date)
        self._fixed_offs: dict[int, list[tuple[int, date, date | None]]] = {}
        self._flex_offs: dict[int, set[int]] = {}
        for o in self.weekly_offs:
            if o.is_fixed:
                self._fixed_offs.setdefault(o.employee_id, []).append(
                    (o.day_of_week, o.effective_from, o.effective_until))
            else:
                self._flex_offs.setdefault(o.employee_id, set()).add(o.day_of_week)
        self._holiday_dates: dict[int | None, set[date]] = {}
        for h in self.holidays:
            self._holiday_dates.setdefault(h.brand_id, set()).add(h.holiday_date)

    @staticmethod
    def _covers(frm: date, until: date | None, d: date) -> bool:
        return frm <= d and (until is None or d <= until)

    def has_demand(self, brand_id: int, process_id: int) -> bool:
        return (brand_id, process_id) in self._cov_by_pair or (brand_id, process_id) in self._asg_by_pair

    def is_operating(self, brand_id: int, process_id: int, d: date) -> bool:
        cals = [c for c in self.calendars
                if c.brand_id == brand_id and self._covers(c.effective_from, c.effective_until, d)]
        specific = [c for c in cals if c.process_id == process_id]
        generic = [c for c in cals if c.process_id is None]
        cal = specific[0] if specific else (generic[0] if generic else None)
        if cal is None:
            return True
        rule, dow = cal.operating_rule, d.weekday()
        is_hol = d in self._holiday_dates.get(None, set()) or d in self._holiday_dates.get(brand_id, set())
        if rule == "seven_day":
            return True
        if rule == "daily_except_holidays":
            return not is_hol
        if rule == "sundays_holidays_off":
            return dow != 6 and not is_hol
        if rule == "custom":
            return dow not in (cal.custom_off_weekdays or [])
        return True

    def required_staff(self, brand_id: int, process_id: int, d: date) -> int:
        if not self.is_operating(brand_id, process_id, d):
            return 0
        reqs = [r for r in self._cov_by_pair.get((brand_id, process_id), [])
                if self._covers(r.effective_from, r.effective_until, d)]
        specific = [r for r in reqs if r.specific_date == d]
        if specific:
            return max(r.minimum_staff for r in specific)
        dow_reqs = [r for r in reqs if r.day_of_week == d.weekday() and r.specific_date is None]
        if dow_reqs:
            return max(r.minimum_staff for r in dow_reqs)
        defaults = [r for r in reqs if r.day_of_week is None and r.specific_date is None]
        if defaults:
            return max(r.minimum_staff for r in defaults)
        return 1

    def block_reason(self, emp_id: int, d: date) -> str | None:
        if d in self._leave_dates.get(emp_id, set()):
            return "approved_leave"
        if d in self._unavail.get(emp_id, set()):
            return "unavailable"
        for dow, frm, until in self._fixed_offs.get(emp_id, []):
            if dow == d.weekday() and self._covers(frm, until, d):
                return "weekly_off"
        return None

    def active_assignments_on(self, d: date) -> list[m.Assignment]:
        return [a for a in self.assignments
                if self._covers(a.effective_from, a.effective_until, d)]


def solve_month(
    db: Session,
    year: int,
    month: int,
    pod_ids: list[int] | None = None,
    brand_ids: list[int] | None = None,
    # Kept well under the frontend proxy's 30s timeout: easy months solve in
    # <1s (optimal); hard months return the best feasible solution within this
    # limit instead of risking a gateway timeout.
    time_limit_seconds: int = 12,
) -> dict:
    """Solve one month. Returns dict with solver_status, assignments
    (list of dicts), diagnostics (list of dicts), stats."""
    dates = domain.month_dates(year, month)
    rules = _Rules(db)

    emp_q = db.query(m.Employee).filter(m.Employee.employment_status == "active")
    if pod_ids:
        emp_q = emp_q.filter(m.Employee.pod_id.in_(pod_ids))
    employees = {e.id: e for e in emp_q.all()}

    brand_q = db.query(m.Brand).filter(m.Brand.status == "active")
    if brand_ids:
        brand_q = brand_q.filter(m.Brand.id.in_(brand_ids))
    brands = {b.id: b for b in brand_q.all()}

    processes = {p.id: p for p in db.query(m.Process).filter(m.Process.status == "active").all()}

    # --- Demand: (brand, process, date) -> required staff (in-scope pairs only) ---
    demand: dict[tuple[int, int, date], int] = {}
    for b in brands.values():
        for p in processes.values():
            if not rules.has_demand(b.id, p.id):
                continue
            for d in dates:
                req = rules.required_staff(b.id, p.id, d)
                if req > 0:
                    demand[(b.id, p.id, d)] = req

    # --- Previous roster (churn + locked commitments) ---
    prev = _previous_roster(db, year, month)
    prev_working: set[tuple[int, int, int, date]] = set()
    locked: set[tuple[int, int, int, date]] = set()
    if prev:
        for ra in db.query(m.RosterAssignment).filter(
            m.RosterAssignment.roster_id == prev.id,
            m.RosterAssignment.assignment_status == "working",
        ).all():
            key = (ra.employee_id, ra.brand_id, ra.process_id, ra.work_date)
            prev_working.add(key)
            if ra.is_locked:
                locked.add(key)

    # --- Build model ---
    model = cp_model.CpModel()
    x: dict[tuple[int, int, int, date], cp_model.IntVar] = {}

    for d in dates:
        for a in rules.active_assignments_on(d):
            if a.employee_id not in employees or a.brand_id not in brands:
                continue
            if a.process_id not in processes:
                continue
            if (a.brand_id, a.process_id, d) not in demand:
                continue  # process closed / not required that day (H4/H5)
            if rules.block_reason(a.employee_id, d) is not None:
                continue  # H1/H2/H3
            key = (a.employee_id, a.brand_id, a.process_id, d)
            if key not in x:
                x[key] = model.NewBoolVar(f"x_{a.employee_id}_{a.brand_id}_{a.process_id}_{d.isoformat()}")

    # H6: minimum coverage
    by_demand: dict[tuple[int, int, date], list] = {}
    for key, var in x.items():
        by_demand.setdefault((key[1], key[2], key[3]), []).append(var)
    empty_slots = [k for k in demand if not by_demand.get(k)]
    if empty_slots:
        # A required slot with zero eligible employees is genuinely infeasible —
        # return diagnostics immediately instead of letting the model pass silently.
        return {
            "solver_status": "infeasible",
            "assignments": [],
            "diagnostics": _diagnostics(rules, demand, employees, brands, processes, dates),
            "stats": {"variables": len(x), "demand_slots": len(demand),
                      "employees": len(employees), "brands": len(brands),
                      "objective": None, "empty_slots": len(empty_slots)},
        }
    for key, req in demand.items():
        model.Add(sum(by_demand[key]) >= req)

    # worked[e,d] indicator + H8 daily capacity
    worked: dict[tuple[int, date], cp_model.IntVar] = {}
    by_emp_day: dict[tuple[int, date], list] = {}
    for (e, b, p, d), var in x.items():
        by_emp_day.setdefault((e, d), []).append(var)
    for (e, d), vars_here in by_emp_day.items():
        w = model.NewBoolVar(f"w_{e}_{d.isoformat()}")
        model.AddMaxEquality(w, vars_here)
        worked[(e, d)] = w
        model.Add(sum(vars_here) <= employees[e].max_daily_workload)  # H8

    # H9: weekly capacity (ISO weeks)
    weeks: dict[tuple[int, int], list] = {}
    for (e, d), w in worked.items():
        iso = d.isocalendar()
        weeks.setdefault((e, iso[0] * 100 + iso[1]), []).append(w)
    for (e, _wk), ws in weeks.items():
        model.Add(sum(ws) <= employees[e].max_weekly_workload)

    # H12: locked commitments fixed
    for key in locked:
        if key in x:
            model.Add(x[key] == 1)

    # --- Soft objective ---
    penalties = []

    # Preferred / flexible weekly offs missed
    for (e, d), w in worked.items():
        emp = employees[e]
        pref = emp.preferred_weekly_off
        if (pref is not None and d.weekday() == pref) or d.weekday() in rules._flex_offs.get(e, set()):
            penalties.append(WEIGHTS["preferred_off_missed"] * w)

    # Workload balance: minimise (max - min) total working days
    totals = {}
    for e in employees:
        ws = [worked[(e, d)] for d in dates if (e, d) in worked]
        t = model.NewIntVar(0, len(dates), f"tot_{e}")
        if ws:
            model.Add(t == sum(ws))
        else:
            model.Add(t == 0)
        totals[e] = t
    if totals:
        mx = model.NewIntVar(0, len(dates), "max_work")
        mn = model.NewIntVar(0, len(dates), "min_work")
        model.AddMaxEquality(mx, list(totals.values()))
        model.AddMinEquality(mn, list(totals.values()))
        penalties.append(WEIGHTS["workload_imbalance"] * (mx - mn))
        # Zero weekly-off penalty
        for e, t in totals.items():
            no_off = model.NewBoolVar(f"no_off_{e}")
            model.Add(t == len(dates)).OnlyEnforceIf(no_off)
            model.Add(t < len(dates)).OnlyEnforceIf(no_off.Not())
            penalties.append(WEIGHTS["zero_weekly_off"] * no_off)

    # Churn vs previous roster (stability)
    for key, var in x.items():
        if key in prev_working:
            penalties.append(WEIGHTS["churn"] * (1 - var))
        else:
            penalties.append(1 * var)

    # Consecutive working days > 6 penalty (rolling 7-day windows)
    for e in employees:
        for i in range(len(dates) - 6):
            window = [worked.get((e, dates[j])) for j in range(i, i + 7)]
            if all(w is not None for w in window):
                run = model.NewBoolVar(f"run_{e}_{i}")
                model.Add(sum(window) == 7).OnlyEnforceIf(run)
                model.Add(sum(window) < 7).OnlyEnforceIf(run.Not())
                penalties.append(WEIGHTS["consecutive_days"] * run)

    model.Minimize(sum(penalties))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit_seconds)
    solver.parameters.num_search_workers = 8
    status = solver.Solve(model)

    status_name = {
        cp_model.OPTIMAL: "optimal",
        cp_model.FEASIBLE: "feasible",
        cp_model.INFEASIBLE: "infeasible",
        cp_model.MODEL_INVALID: "invalid",
        cp_model.UNKNOWN: "unknown",
    }.get(status, "unknown")

    assignments: list[dict] = []
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for (e, b, p, d), var in x.items():
            if solver.Value(var) == 1:
                assignments.append({
                    "employee_id": e, "brand_id": b, "process_id": p,
                    "work_date": d, "assignment_status": "working",
                    "is_locked": (e, b, p, d) in locked,
                })
        # Explicit off/leave rows for every in-scope employee × date not working
        working_emp_days = {(a["employee_id"], a["work_date"]) for a in assignments}
        for e in employees:
            for d in dates:
                if (e, d) in working_emp_days:
                    continue
                reason = rules.block_reason(e, d)
                if reason == "approved_leave":
                    st = "leave"
                elif reason == "weekly_off":
                    st = "weekly_off"
                elif reason == "unavailable":
                    st = "unavailable"
                else:
                    st = "not_required"
                assignments.append({
                    "employee_id": e, "brand_id": None, "process_id": None,
                    "work_date": d, "assignment_status": st, "is_locked": False,
                })

    diagnostics = []
    if status_name not in ("optimal", "feasible"):
        diagnostics = _diagnostics(rules, demand, employees, brands, processes, dates)

    return {
        "solver_status": status_name,
        "assignments": assignments,
        "diagnostics": diagnostics,
        "stats": {
            "variables": len(x),
            "demand_slots": len(demand),
            "employees": len(employees),
            "brands": len(brands),
            "objective": solver.ObjectiveValue() if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else None,
        },
    }


def _diagnostics(rules: _Rules, demand, employees, brands, processes, dates) -> list[dict]:
    """Per (brand, process, date): required vs eligible-available + block reasons."""
    out = []
    for (b, p, d), req in sorted(demand.items()):
        eligible = []
        reasons: dict[str, int] = {}
        for a in rules.active_assignments_on(d):
            if a.brand_id != b or a.process_id != p or a.employee_id not in employees:
                continue
            eligible.append(a.employee_id)
            r = rules.block_reason(a.employee_id, d)
            if r:
                reasons[r] = reasons.get(r, 0) + 1
        available = len(eligible) - sum(reasons.values())
        if available < req:
            brand = brands.get(b)
            proc = processes.get(p)
            bname = brand.brand_name if brand else f"Brand {b}"
            pname = proc.process_code if proc else f"Process {p}"
            reason_text = ", ".join(f"{k.replace('_', ' ')} ×{v}" for k, v in reasons.items()) or "no eligible assignment"
            if not eligible:
                action = (
                    f"No employee has an active assignment for {pname} on {bname}. "
                    "Add an assignment (Resource Allocation) or a backup employee, then regenerate."
                )
            elif available == 0:
                action = (
                    f"All {len(eligible)} eligible employee(s) are blocked ({reason_text}). "
                    "Approve a backup assignment, adjust weekly offs, or change the coverage requirement."
                )
            else:
                action = (
                    f"Only {available} of {req} required staff available ({reason_text}). "
                    "Add a backup employee or reduce minimum coverage for this date."
                )
            out.append({
                "brand_id": b, "process_id": p, "date": d,
                "required": req, "eligible": len(eligible), "available": available,
                "block_reasons": reasons,
                "description": (
                    f"{bname} / {pname} on {d.isoformat()}: requires {req} staff, "
                    f"{available} available ({reason_text})."
                ),
                "suggested_resolution": action,
            })
    return out
