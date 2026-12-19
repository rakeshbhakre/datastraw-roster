"""Shared fixtures: isolated SQLite DB per test module."""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app import models as m
from app.auth import hash_password

EFF = date(2026, 1, 1)


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


def make_employee(db, code, name, off_day=None, daily=2, weekly=6):
    e = m.Employee(employee_code=code, full_name=name, email=f"{code.lower()}@t.test",
                   employment_status="active", max_daily_workload=daily,
                   max_weekly_workload=weekly, preferred_weekly_off=off_day)
    db.add(e)
    db.flush()
    if off_day is not None:
        db.add(m.WeeklyOff(employee_id=e.id, day_of_week=off_day,
                           effective_from=EFF, is_fixed=True))
    return e


def make_brand_process(db, bcode="B1", pcode="CS", rule="seven_day", min_staff=1):
    b = m.Brand(brand_name=f"Brand {bcode}", brand_code=bcode)
    p = m.Process(process_name=f"Process {pcode}", process_code=pcode)
    db.add_all([b, p])
    db.flush()
    db.add(m.OperatingCalendar(brand_id=b.id, process_id=None,
                               calendar_name="default", operating_rule=rule,
                               effective_from=EFF))
    db.add(m.CoverageRequirement(brand_id=b.id, process_id=p.id,
                                 minimum_staff=min_staff, effective_from=EFF))
    db.flush()
    return b, p


def assign(db, emp, brand, proc, primary=True):
    a = m.Assignment(employee_id=emp.id, brand_id=brand.id, process_id=proc.id,
                     effective_from=EFF, is_primary=primary,
                     priority=1 if primary else 2, status="active")
    db.add(a)
    db.flush()
    return a


def make_user(db, email="mgr@t.test", role="manager"):
    u = m.User(email=email, password_hash=hash_password("Secret123!"),
               full_name="Test Manager", role=role)
    db.add(u)
    db.flush()
    return u
