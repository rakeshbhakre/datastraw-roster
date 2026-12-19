"""Availability, leaves, weekly offs, comp-offs, holidays."""
from datetime import date

import pytest
from fastapi import HTTPException

from app import domain, models as m
from app.routers.availability import consume_comp_off
from conftest import EFF, make_employee, make_user


def test_approved_leave_blocks_pending_does_not(db):
    e = make_employee(db, "E1", "Emp One")
    db.add(m.Leave(employee_id=e.id, start_date=date(2026, 1, 10),
                   end_date=date(2026, 1, 12), status="approved"))
    db.add(m.Leave(employee_id=e.id, start_date=date(2026, 1, 20),
                   end_date=date(2026, 1, 20), status="pending"))
    db.flush()
    assert domain.employee_block_reason(db, e, date(2026, 1, 10)) == "approved_leave"
    assert domain.employee_block_reason(db, e, date(2026, 1, 20)) is None  # pending ≠ block
    assert domain.employee_block_reason(db, e, date(2026, 1, 15)) is None


def test_fixed_weekly_off_blocks_flexible_does_not(db):
    e = make_employee(db, "E1", "Emp One", off_day=0)  # Monday fixed
    db.add(m.WeeklyOff(employee_id=e.id, day_of_week=2, effective_from=EFF, is_fixed=False))
    db.flush()
    assert domain.employee_block_reason(db, e, date(2026, 1, 5)) == "weekly_off"  # Monday
    assert domain.employee_block_reason(db, e, date(2026, 1, 7)) is None          # Wed flexible


def test_explicit_unavailability_blocks(db):
    e = make_employee(db, "E1", "Emp One")
    db.add(m.Availability(employee_id=e.id, date=date(2026, 1, 8),
                          availability_status="unavailable"))
    db.flush()
    assert domain.employee_block_reason(db, e, date(2026, 1, 8)) == "unavailable"


def test_comp_off_consume_once(db):
    e = make_employee(db, "E1", "Emp One")
    u = make_user(db)
    c = m.CompOff(employee_id=e.id, earned_date=date(2025, 12, 1),
                  available_date=date(2026, 1, 15), status="available")
    db.add(c)
    db.flush()
    out = consume_comp_off(c.id, db, u)
    assert out["status"] == "consumed"
    leave = db.get(m.Leave, out["leave_id"])
    assert leave.status == "approved" and leave.start_date == date(2026, 1, 15)
    with pytest.raises(HTTPException):
        consume_comp_off(c.id, db, u)  # second consume must fail


def test_holiday_scoping_company_vs_brand(db):
    from conftest import make_brand_process
    b1, _ = make_brand_process(db, bcode="B1", pcode="CS")
    b2, _ = make_brand_process(db, bcode="B2", pcode="ACC")
    db.add(m.PublicHoliday(holiday_name="Co", holiday_date=date(2026, 1, 26)))
    db.add(m.PublicHoliday(holiday_name="BrandOnly", holiday_date=date(2026, 1, 27),
                           brand_id=b1.id))
    db.flush()
    assert date(2026, 1, 26) in domain.holidays_for(db, b1.id, date(2026, 1, 1), date(2026, 1, 31))
    assert date(2026, 1, 26) in domain.holidays_for(db, b2.id, date(2026, 1, 1), date(2026, 1, 31))
    assert date(2026, 1, 27) in domain.holidays_for(db, b1.id, date(2026, 1, 1), date(2026, 1, 31))
    assert date(2026, 1, 27) not in domain.holidays_for(db, b2.id, date(2026, 1, 1), date(2026, 1, 31))
