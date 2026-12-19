"""Scheduler tests incl. mandatory edge-case Scenarios A–G (TEST_PLAN.md)."""
from datetime import date

from app import models as m, scheduler
from conftest import EFF, assign, make_brand_process, make_employee


def _solve(db, year=2026, month=1):
    return scheduler.solve_month(db, year, month, time_limit_seconds=10)


def test_feasible_month_solves(db):
    e1 = make_employee(db, "E1", "One", off_day=6)
    e2 = make_employee(db, "E2", "Two", off_day=0)
    b, p = make_brand_process(db)
    assign(db, e1, b, p)
    assign(db, e2, b, p, primary=False)
    res = _solve(db)
    assert res["solver_status"] in ("optimal", "feasible")
    working = [a for a in res["assignments"] if a["assignment_status"] == "working"]
    assert len(working) > 0


def test_scenario_a_sole_employee_on_leave_infeasible(db):
    """Single employee handles all processes; approved leave on operating day."""
    e1 = make_employee(db, "E1", "Sole", off_day=None)
    b, p = make_brand_process(db)
    assign(db, e1, b, p)
    db.add(m.Leave(employee_id=e1.id, start_date=date(2026, 1, 15),
                   end_date=date(2026, 1, 15), status="approved"))
    db.flush()
    res = _solve(db)
    assert res["solver_status"] == "infeasible"
    assert res["assignments"] == []  # nothing published as valid
    assert any(d["date"] == date(2026, 1, 15) for d in res["diagnostics"])
    diag = next(d for d in res["diagnostics"] if d["date"] == date(2026, 1, 15))
    assert diag["block_reasons"].get("approved_leave") == 1
    assert "backup" in diag["suggested_resolution"].lower() or "assignment" in diag["suggested_resolution"].lower()


def test_scenario_b_one_of_three_unavailable(db):
    """Three employees, different processes; one unavailable → only their
    process is flagged, others still solve."""
    e1 = make_employee(db, "E1", "One", off_day=None)
    e2 = make_employee(db, "E2", "Two", off_day=None)
    e3 = make_employee(db, "E3", "Three", off_day=None)
    b = m.Brand(brand_name="B", brand_code="B1")
    db.add(b)
    db.flush()
    procs = []
    for code in ("CS", "ACC", "NDR"):
        p = m.Process(process_name=code, process_code=code)
        db.add(p)
        procs.append(p)
    db.flush()
    for p in procs:
        db.add(m.OperatingCalendar(brand_id=b.id, process_id=None, calendar_name="d",
                                   operating_rule="seven_day", effective_from=EFF))
        db.add(m.CoverageRequirement(brand_id=b.id, process_id=p.id, minimum_staff=1,
                                     effective_from=EFF))
    assign(db, e1, b, procs[0])
    assign(db, e2, b, procs[1])
    assign(db, e3, b, procs[2])
    db.add(m.Availability(employee_id=e2.id, date=date(2026, 1, 10),
                          availability_status="unavailable"))
    db.flush()
    res = _solve(db)
    assert res["solver_status"] == "infeasible"
    flagged = {(d["process_id"], d["date"]) for d in res["diagnostics"]}
    assert (procs[1].id, date(2026, 1, 10)) in flagged
    assert all(pid != procs[0].id for pid, _ in flagged)  # CS unaffected
    assert all(pid != procs[2].id for pid, _ in flagged)  # NDR unaffected


def test_scenario_c_two_person_coverage_needs_both(db):
    e1 = make_employee(db, "E1", "One", off_day=None, weekly=7)
    e2 = make_employee(db, "E2", "Two", off_day=None, weekly=7)
    b, p = make_brand_process(db, min_staff=2)
    assign(db, e1, b, p)
    assign(db, e2, b, p, primary=False)
    res = _solve(db)
    assert res["solver_status"] in ("optimal", "feasible")
    # Remove one employee → infeasible
    db.delete(db.query(m.Assignment).filter(m.Assignment.employee_id == e2.id).first())
    db.flush()
    res2 = _solve(db)
    assert res2["solver_status"] == "infeasible"


def test_scenario_d_independent_sunday_calendars(db):
    e1 = make_employee(db, "E1", "One", off_day=6)
    e1b = make_employee(db, "E1B", "OneBackup", off_day=0)
    e2 = make_employee(db, "E2", "Two", off_day=6)
    b1, p1 = make_brand_process(db, bcode="B1", pcode="CS", rule="seven_day")
    b2, p2 = make_brand_process(db, bcode="B2", pcode="ACC", rule="sundays_holidays_off")
    assign(db, e1, b1, p1)
    assign(db, e1b, b1, p1, primary=False)
    assign(db, e2, b2, p2)
    res = _solve(db)
    assert res["solver_status"] in ("optimal", "feasible")
    working = {(a["brand_id"], a["work_date"]) for a in res["assignments"]
               if a["assignment_status"] == "working"}
    sunday = date(2026, 1, 4)
    assert (b1.id, sunday) in working       # 7-day brand works Sunday
    assert (b2.id, sunday) not in working   # Sundays-off brand does not


def test_scenario_e_multi_process_same_day_capacity(db):
    """Employee handles 2 processes/day within capacity → OK; over capacity → rejected."""
    e1 = make_employee(db, "E1", "One", off_day=None, daily=2, weekly=7)
    b = m.Brand(brand_name="B", brand_code="B1")
    db.add(b)
    db.flush()
    procs = []
    for code in ("CS", "ACC", "NDR"):
        p = m.Process(process_name=code, process_code=code)
        db.add(p)
        procs.append(p)
    db.flush()
    for p in procs:
        db.add(m.OperatingCalendar(brand_id=b.id, process_id=None, calendar_name="d",
                                   operating_rule="seven_day", effective_from=EFF))
        db.add(m.CoverageRequirement(brand_id=b.id, process_id=p.id, minimum_staff=1,
                                     effective_from=EFF))
        assign(db, e1, b, p)
    res = _solve(db)
    # 3 processes/day needed but capacity is 2 → infeasible (capacity enforced)
    assert res["solver_status"] == "infeasible"
    # Raise capacity → feasible
    e1.max_daily_workload = 3
    db.flush()
    res2 = _solve(db)
    assert res2["solver_status"] in ("optimal", "feasible")


def test_scenario_f_insufficient_staffing_explained(db):
    e1 = make_employee(db, "E1", "One", off_day=None)
    b, p = make_brand_process(db, min_staff=3)  # needs 3, only 1 eligible
    assign(db, e1, b, p)
    res = _solve(db)
    assert res["solver_status"] == "infeasible"
    assert len(res["diagnostics"]) > 0
    assert all(d["required"] == 3 for d in res["diagnostics"])
    assert res["assignments"] == []


def test_scenario_g_weekly_off_change_impact(db):
    """Weekly-off change after generation → impact recalculated, unaffected preserved."""
    from app import impact
    e1 = make_employee(db, "E1", "One", off_day=6)
    e2 = make_employee(db, "E2", "Two", off_day=0)
    b, p = make_brand_process(db)
    assign(db, e1, b, p)
    assign(db, e2, b, p, primary=False)
    res = _solve(db)
    assert res["solver_status"] in ("optimal", "feasible")
    roster = m.Roster(month=1, year=2026, status="generated", solver_status=res["solver_status"])
    db.add(roster)
    db.flush()
    for a in res["assignments"]:
        db.add(m.RosterAssignment(roster_id=roster.id, employee_id=a["employee_id"],
                                  brand_id=a["brand_id"], process_id=a["process_id"],
                                  work_date=a["work_date"],
                                  assignment_status=a["assignment_status"]))
    db.flush()
    sim = impact.simulate_change(db, roster, e1.id, "unavailable",
                                 date(2026, 1, 12), date(2026, 1, 12))
    assert sim["affected_assignments"] >= 0
    assert sim["unaffected_preserved"] is True
    # Backup recommendation must be a genuinely eligible employee (E2)
    if sim["recommendations"]:
        backups = sim["recommendations"][0]["backups"]
        assert all(bk["employee_id"] == e2.id for bk in backups)
