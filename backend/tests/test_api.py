"""API integration tests: auth, CRUD, roster lifecycle, export."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.auth import hash_password
from app import models as m


@pytest.fixture()
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)
    db = session()
    db.add(m.User(email="mgr@t.test", password_hash=hash_password("Secret123!"),
                  full_name="Mgr", role="manager"))
    db.add(m.User(email="emp@t.test", password_hash=hash_password("Secret123!"),
                  full_name="Emp", role="employee"))
    db.commit()

    def override():
        s = session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _token(client, email="mgr@t.test"):
    r = client.post("/api/auth/login", json={"email": email, "password": "Secret123!"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_auth_required(client):
    assert client.get("/api/employees").status_code == 401
    assert client.get("/api/employees", headers=_token(client, "emp@t.test")).status_code == 200


def test_employee_crud_and_rbac(client):
    h = _token(client)
    r = client.post("/api/employees", json={
        "employee_code": "DS-100", "full_name": "New Person",
        "email": "new@t.test"}, headers=h)
    assert r.status_code == 201
    eid = r.json()["id"]
    # employee role cannot create employees
    assert client.post("/api/employees", json={
        "employee_code": "DS-101", "full_name": "X", "email": "x@t.test"},
        headers=_token(client, "emp@t.test")).status_code == 403
    # archive
    assert client.delete(f"/api/employees/{eid}", headers=h).status_code == 200
    detail = client.get(f"/api/employees/{eid}", headers=h).json()
    assert detail["employment_status"] == "archived"


def test_brand_process_assignment_flow(client):
    h = _token(client)
    b = client.post("/api/brands", json={"brand_name": "TestBrand", "brand_code": "TB"},
                    headers=h).json()
    p = client.post("/api/processes", json={"process_name": "Support", "process_code": "SUP"},
                    headers=h).json()
    e = client.post("/api/employees", json={
        "employee_code": "DS-200", "full_name": "Worker", "email": "w@t.test"},
        headers=h).json()
    a = client.post("/api/assignments", json={
        "employee_id": e["id"], "brand_id": b["id"], "process_id": p["id"],
        "effective_from": "2026-01-01"}, headers=h)
    assert a.status_code == 201
    lst = client.get(f"/api/assignments?brand_id={b['id']}", headers=h).json()
    assert len(lst) == 1 and lst[0]["employee_name"] == "Worker"


def test_leave_approve_reject(client):
    h = _token(client)
    e = client.post("/api/employees", json={
        "employee_code": "DS-300", "full_name": "L", "email": "l@t.test"}, headers=h).json()
    lv = client.post("/api/leaves", json={
        "employee_id": e["id"], "start_date": "2026-02-01", "end_date": "2026-02-02"},
        headers=h).json()
    assert lv["status"] == "pending"
    assert client.put(f"/api/leaves/{lv['id']}/approve", headers=h).json()["status"] == "approved"
    # double-approve rejected
    assert client.put(f"/api/leaves/{lv['id']}/approve", headers=h).status_code == 409


def test_roster_lifecycle_and_export(client):
    h = _token(client)
    e = client.post("/api/employees", json={
        "employee_code": "DS-400", "full_name": "Solo", "email": "s@t.test", "max_weekly_workload": 7}, headers=h).json()
    b = client.post("/api/brands", json={"brand_name": "SoloBrand", "brand_code": "SB"},
                    headers=h).json()
    p = client.post("/api/processes", json={"process_name": "CS", "process_code": "CSX"},
                    headers=h).json()
    client.post("/api/assignments", json={
        "employee_id": e["id"], "brand_id": b["id"], "process_id": p["id"],
        "effective_from": "2026-01-01"}, headers=h)
    client.post("/api/calendars", json={
        "brand_id": b["id"], "calendar_name": "7day", "operating_rule": "seven_day",
        "effective_from": "2026-01-01"}, headers=h)
    client.post("/api/coverage", json={
        "brand_id": b["id"], "process_id": p["id"], "minimum_staff": 1,
        "effective_from": "2026-01-01"}, headers=h)
    gen = client.post("/api/rosters/generate", json={"month": 1, "year": 2026}, headers=h)
    assert gen.status_code == 201
    rid = gen.json()["id"]
    assert gen.json()["solver_status"] in ("optimal", "feasible")
    v = client.get(f"/api/rosters/{rid}/validation", headers=h).json()
    assert v["publishable"] is True
    pub = client.post(f"/api/rosters/{rid}/publish", headers=h)
    assert pub.status_code == 200 and pub.json()["status"] == "published"
    # Published rosters are read-only: every mutation path must return 409
    rows = client.get(f"/api/rosters/{rid}/assignments", headers=h).json()
    aid = rows[0]["id"]
    ed = client.post(f"/api/rosters/{rid}/edit",
                     json={"assignment_id": aid, "action": "reassign", "employee_id": 1},
                     headers=h)
    assert ed.status_code == 409
    pt = client.patch(f"/api/rosters/{rid}/assignments/{aid}",
                      json={"assignment_status": "weekly_off"}, headers=h)
    assert pt.status_code == 409
    ac = client.post(f"/api/rosters/{rid}/apply-change",
                     json={"employee_id": 1, "change_type": "leave",
                           "start_date": "2026-01-05", "end_date": "2026-01-06"},
                     headers=h)
    assert ac.status_code == 409
    csv_r = client.get(f"/api/rosters/{rid}/export?format=csv", headers=h)
    assert csv_r.status_code == 200 and "Date,Employee" in csv_r.text
    xlsx_r = client.get(f"/api/rosters/{rid}/export?format=xlsx", headers=h)
    assert xlsx_r.status_code == 200 and len(xlsx_r.content) > 1000


def test_publish_blocked_when_infeasible(client):
    h = _token(client)
    e = client.post("/api/employees", json={
        "employee_code": "DS-500", "full_name": "Solo2", "email": "s2@t.test"}, headers=h).json()
    b = client.post("/api/brands", json={"brand_name": "B2", "brand_code": "B2X"},
                    headers=h).json()
    p = client.post("/api/processes", json={"process_name": "P2", "process_code": "P2X"},
                    headers=h).json()
    client.post("/api/assignments", json={
        "employee_id": e["id"], "brand_id": b["id"], "process_id": p["id"],
        "effective_from": "2026-01-01"}, headers=h)
    client.post("/api/calendars", json={
        "brand_id": b["id"], "calendar_name": "7day", "operating_rule": "seven_day",
        "effective_from": "2026-01-01"}, headers=h)
    client.post("/api/coverage", json={
        "brand_id": b["id"], "process_id": p["id"], "minimum_staff": 5,
        "effective_from": "2026-01-01"}, headers=h)
    gen = client.post("/api/rosters/generate", json={"month": 1, "year": 2026}, headers=h)
    assert gen.json()["solver_status"] == "infeasible"
    assert gen.json()["status"] == "draft"
    assert len(gen.json()["diagnostics"]) > 0
    pub = client.post(f"/api/rosters/{gen.json()['id']}/publish", headers=h)
    assert pub.status_code == 409  # invalid roster cannot be published
