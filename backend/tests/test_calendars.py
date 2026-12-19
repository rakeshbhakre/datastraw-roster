"""Operating-calendar rules (PDF §3B)."""
from datetime import date

from app import domain, models as m
from conftest import EFF, make_brand_process


def test_seven_day_includes_sundays_and_holidays(db):
    b, p = make_brand_process(db, rule="seven_day")
    db.add(m.PublicHoliday(holiday_name="H", holiday_date=date(2026, 1, 4)))  # a Sunday
    db.flush()
    assert domain.is_operating(db, b.id, p.id, date(2026, 1, 4)) is True  # Sunday + holiday
    assert domain.is_operating(db, b.id, p.id, date(2026, 1, 5)) is True


def test_daily_except_holidays(db):
    b, p = make_brand_process(db, rule="daily_except_holidays")
    from app import models as m
    db.add(m.PublicHoliday(holiday_name="H", holiday_date=date(2026, 1, 5)))
    db.flush()
    assert domain.is_operating(db, b.id, p.id, date(2026, 1, 5)) is False  # holiday
    assert domain.is_operating(db, b.id, p.id, date(2026, 1, 4)) is True   # Sunday OK


def test_sundays_holidays_off(db):
    b, p = make_brand_process(db, rule="sundays_holidays_off")
    from app import models as m
    db.add(m.PublicHoliday(holiday_name="H", holiday_date=date(2026, 1, 5)))
    db.flush()
    assert domain.is_operating(db, b.id, p.id, date(2026, 1, 4)) is False  # Sunday
    assert domain.is_operating(db, b.id, p.id, date(2026, 1, 5)) is False  # holiday (Mon)
    assert domain.is_operating(db, b.id, p.id, date(2026, 1, 6)) is True   # Tuesday


def test_process_calendar_overrides_brand_default(db):
    b, p = make_brand_process(db, rule="seven_day")
    from app import models as m
    db.add(m.OperatingCalendar(brand_id=b.id, process_id=p.id, calendar_name="p-specific",
                               operating_rule="sundays_holidays_off", effective_from=EFF))
    db.flush()
    # Brand default says 7-day, process-specific says Sundays off → process wins
    assert domain.is_operating(db, b.id, p.id, date(2026, 1, 4)) is False
    assert domain.is_operating(db, b.id, p.id, date(2026, 1, 5)) is True


def test_custom_calendar(db):
    b, p = make_brand_process(db, rule="custom")
    from app import models as m
    cal = db.query(m.OperatingCalendar).first()
    cal.custom_off_weekdays = [4, 5]  # Fri, Sat off
    db.flush()
    assert domain.is_operating(db, b.id, p.id, date(2026, 1, 2)) is False  # Friday
    assert domain.is_operating(db, b.id, p.id, date(2026, 1, 5)) is True   # Monday


def test_required_staff_specific_date_and_dow(db):
    b, p = make_brand_process(db, rule="seven_day", min_staff=1)
    from app import models as m
    db.add(m.CoverageRequirement(brand_id=b.id, process_id=p.id, day_of_week=6,
                                 minimum_staff=2, effective_from=EFF))
    db.add(m.CoverageRequirement(brand_id=b.id, process_id=p.id,
                                 specific_date=date(2026, 1, 10), minimum_staff=3,
                                 effective_from=EFF))
    db.flush()
    assert domain.required_staff(db, b.id, p.id, date(2026, 1, 4)) == 2   # Sunday
    assert domain.required_staff(db, b.id, p.id, date(2026, 1, 10)) == 3  # specific date
    assert domain.required_staff(db, b.id, p.id, date(2026, 1, 5)) == 1   # default


def test_no_phantom_demand_outside_effective_windows(db):
    """Coverage/assignments effective 2026 must not create demand in 2025."""
    from conftest import make_employee, assign
    e = make_employee(db, "E1", "One")
    b, p = make_brand_process(db, min_staff=2)  # effective 2026-01-01
    assign(db, e, b, p)
    assert domain.required_staff(db, b.id, p.id, date(2025, 6, 15)) == 0
    assert domain.required_staff(db, b.id, p.id, date(2026, 1, 5)) >= 1
    # assignment-only pair: demand only while the assignment covers the date
    b2 = m.Brand(brand_name="B2", brand_code="BX")
    p2 = m.Process(process_name="P2", process_code="PX")
    db.add_all([b2, p2])
    db.flush()
    a2 = assign(db, e, b2, p2)
    assert domain.required_staff(db, b2.id, p2.id, date(2026, 1, 5)) == 1
    assert domain.required_staff(db, b2.id, p2.id, date(2025, 6, 15)) == 0
