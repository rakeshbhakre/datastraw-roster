"""Independent validator: catches injected violations; publish gate blocks."""
from datetime import date

from app import models as m, validator
from conftest import EFF, assign, make_brand_process, make_employee


def _roster_with(db, rows):
    r = m.Roster(month=1, year=2026, status="generated")
    db.add(r)
    db.flush()
    for emp, brand, proc, d in rows:
        db.add(m.RosterAssignment(roster_id=r.id, employee_id=emp.id,
                                  brand_id=brand.id, process_id=proc.id,
                                  work_date=d, assignment_status="working"))
    db.flush()
    return r


def test_validator_catches_coverage_gap(db):
    e1 = make_employee(db, "E1", "One", off_day=None)
    b, p = make_brand_process(db)
    assign(db, e1, b, p)
    r = _roster_with(db, [])  # empty roster → every slot is a gap
    issues = validator.validate_roster(db, r)
    assert any(i["severity"] == "critical" and i["conflict_type"] == "coverage_gap" for i in issues)


def test_validator_catches_leave_and_off_violations(db):
    e1 = make_employee(db, "E1", "One", off_day=0)  # Monday off
    b, p = make_brand_process(db)
    assign(db, e1, b, p)
    db.add(m.Leave(employee_id=e1.id, start_date=date(2026, 1, 6),
                   end_date=date(2026, 1, 6), status="approved"))
    db.flush()
    r = _roster_with(db, [(e1, b, p, date(2026, 1, 5)), (e1, b, p, date(2026, 1, 6))])
    issues = validator.validate_roster(db, r)
    types = {i["conflict_type"] for i in issues}
    assert "weekly_off" in types   # Jan 5 is a Monday
    assert "leave" in types        # Jan 6 approved leave


def test_validator_catches_capacity_violation(db):
    e1 = make_employee(db, "E1", "One", off_day=None, daily=1)
    b = m.Brand(brand_name="B", brand_code="B1")
    db.add(b)
    db.flush()
    procs = []
    for code in ("CS", "ACC"):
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
    r = _roster_with(db, [(e1, b, procs[0], date(2026, 1, 5)),
                          (e1, b, procs[1], date(2026, 1, 5))])
    issues = validator.validate_roster(db, r)
    assert any(i["conflict_type"] == "capacity" for i in issues)


def test_validator_clean_roster_has_no_critical(db):
    e1 = make_employee(db, "E1", "One", off_day=None, weekly=7)
    e2 = make_employee(db, "E2", "Two", off_day=None, weekly=7)
    b, p = make_brand_process(db)
    assign(db, e1, b, p)
    assign(db, e2, b, p, primary=False)
    # Cover every day of Jan 2026 with e1 (no offs, no leaves)
    rows = [(e1, b, p, date(2026, 1, d)) for d in range(1, 32)]
    r = _roster_with(db, rows)
    issues = validator.validate_roster(db, r)
    assert [i for i in issues if i["severity"] == "critical"] == []
