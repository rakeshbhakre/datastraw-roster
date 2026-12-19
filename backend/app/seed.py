"""Deterministic demo dataset (seed=42). Reproducible on every run.

36 employees · 5 pods (5 leads) · 20 brands (16 single-resource = 80%,
4 multi-resource) · 6 processes · mixed calendars · holidays · leaves ·
comp-offs · shared backup pool for 365-day single-resource brands.
"""
import random
from datetime import date, timedelta

from .auth import hash_password
from .database import Base, SessionLocal, engine
from . import models as m

random.seed(42)

FIRST = ["Aarav", "Priya", "Rohan", "Sneha", "Vikram", "Ananya", "Karan", "Meera",
         "Arjun", "Isha", "Nikhil", "Kavya", "Rahul", "Divya", "Aditya", "Pooja",
         "Sanjay", "Neha", "Varun", "Ritu", "Amit", "Shreya", "Kunal", "Tanvi",
         "Manoj", "Aisha", "Ravi", "Nisha", "Deepak", "Kiran", "Pallavi", "Suresh",
         "Geeta", "Harsh", "Lakshmi", "Vivek"]
LAST = ["Sharma", "Patel", "Iyer", "Khan", "Reddy", "Nair", "Gupta", "Mehta",
        "Singh", "Kulkarni", "Rao", "Das", "Joshi", "Pillai", "Verma", "Chopra",
        "Bose", "Kaur", "Menon", "Shetty", "Pandey", "Dutta", "Hegde", "Naidu",
        "Bhatt", "Kamat", "Desai", "Mishra", "Rana", "Saxena", "Tiwari", "Yadav",
        "Zope", "Ahuja", "Bansal", "Chavan"]

PROCESSES = [
    ("Customer Support", "CS"),
    ("Abandoned Cart Conversions", "ACC"),
    ("Retention", "RET"),
    ("Non-Delivery Report Management", "NDR"),
    ("WhatsApp Commerce", "WH"),
    ("Reviews & UGC", "REV"),
]

# (brand_name, code, calendar_rule, [process codes], primary_employee_index, backup_employee_index|None)
SINGLE_BRANDS = [
    ("Nova Living", "NOVA", "seven_day", ["CS", "ACC"], 0, 30),
    ("UrbanNest", "URBN", "sundays_holidays_off", ["CS", "RET"], 1, None),
    ("GlowKart", "GLOW", "daily_except_holidays", ["CS", "NDR"], 2, None),
    ("FitFuel", "FITF", "seven_day", ["CS", "ACC", "WH"], 3, 31),
    ("PetPals", "PETP", "sundays_holidays_off", ["CS", "REV"], 4, None),
    ("HomeHaven", "HOME", "daily_except_holidays", ["CS", "RET"], 5, None),
    ("StyleKart", "STYL", "seven_day", ["CS", "ACC"], 6, 32),
    ("TechTonic", "TECH", "sundays_holidays_off", ["CS", "NDR"], 7, None),
    ("FreshBasket", "FRSH", "daily_except_holidays", ["CS", "WH"], 8, None),
    ("BabyBloom", "BABY", "seven_day", ["CS", "RET", "REV"], 9, 33),
    ("AutoNest", "AUTO", "sundays_holidays_off", ["CS", "ACC"], 10, None),
    ("SportyHub", "SPOR", "daily_except_holidays", ["CS", "NDR"], 11, None),
    ("BeautyBay", "BEAU", "seven_day", ["CS", "ACC", "RET"], 12, 30),
    ("KitchenKraft", "KITC", "sundays_holidays_off", ["CS", "WH"], 13, None),
    ("TravelNest", "TRVL", "daily_except_holidays", ["CS", "RET"], 14, None),
    ("BookWorm", "BOOK", "sundays_holidays_off", ["CS", "REV"], 15, None),
]

# (brand_name, code, [(employee_index, [process codes])], calendar_rule)
MULTI_BRANDS = [
    ("GreenLeaf", "GRNL", [(16, ["CS"]), (17, ["ACC", "RET"]), (18, ["NDR"])], "seven_day"),
    ("SoundWave", "SNDW", [(19, ["CS"]), (20, ["CS"])], "daily_except_holidays"),  # shared process
    ("CraftCorner", "CRFT", [(21, ["CS"]), (22, ["CS"]), (23, ["ACC"])], "seven_day"),  # CS needs 2/day
    ("MediNest", "MEDI", [(24, ["CS", "NDR"]), (25, ["ACC"])], "sundays_holidays_off"),
]

HOLIDAYS_2026 = [
    ("Republic Day", date(2026, 1, 26), None),
    ("Holi", date(2026, 3, 14), None),
    ("Eid-ul-Fitr", date(2026, 3, 31), None),
    ("Dr. B. R. Ambedkar Jayanti", date(2026, 4, 14), None),
    ("Maharashtra Day", date(2026, 5, 1), None),
    ("Independence Day", date(2026, 8, 15), None),
    ("Gandhi Jayanti", date(2026, 10, 2), None),
    ("Christmas", date(2026, 12, 25), None),
    ("Brand Foundation Day", date(2026, 2, 10), "NOVA"),  # brand-specific
]


def seed():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    eff = date(2026, 1, 1)

    # --- Pods (leads assigned after employees exist) ---
    pods = []
    for i in range(1, 6):
        p = m.Pod(pod_name=f"Pod {chr(64 + i)}", description=f"Operational pod {chr(64 + i)}")
        db.add(p)
        pods.append(p)
    db.flush()

    # --- Employees (36) ---
    employees = []
    for i in range(36):
        name = f"{FIRST[i]} {LAST[i]}"
        e = m.Employee(
            employee_code=f"DS-{i + 1:03d}",
            full_name=name,
            email=f"{FIRST[i].lower()}.{LAST[i].lower()}@datastraw.test",
            phone=f"98{random.randint(10000000, 99999999)}",
            pod_id=pods[i % 5].id,
            employment_status="active",
            joining_date=date(2024, 1, 1) + timedelta(days=random.randint(0, 700)),
            max_daily_workload=2,
            max_weekly_workload=6,
            preferred_weekly_off=i % 7,
        )
        db.add(e)
        employees.append(e)
    db.flush()

    # Pod leads = first employee of each pod
    for i, pod in enumerate(pods):
        pod.pod_lead_employee_id = employees[i * 5].id if i * 5 < len(employees) else employees[i].id

    # --- Processes ---
    procs = {}
    for pname, pcode in PROCESSES:
        p = m.Process(process_name=pname, process_code=pcode, description=f"{pname} operations")
        db.add(p)
        procs[pcode] = p
    db.flush()

    # --- Brands + calendars + assignments ---
    brand_by_code = {}

    def add_brand(name, code, rule, proc_codes, assignments, backup_idx=None):
        b = m.Brand(brand_name=name, brand_code=code, description=f"{name} D2C brand")
        db.add(b)
        db.flush()
        brand_by_code[code] = b
        db.add(m.OperatingCalendar(
            brand_id=b.id, process_id=None, calendar_name=f"{name} default",
            operating_rule=rule, effective_from=eff))
        for pcode in proc_codes:
            db.add(m.CoverageRequirement(
                brand_id=b.id, process_id=procs[pcode].id, minimum_staff=1, effective_from=eff))
        for emp_idx, pcodes in assignments:
            for pcode in pcodes:
                db.add(m.Assignment(
                    employee_id=employees[emp_idx].id, brand_id=b.id,
                    process_id=procs[pcode].id, effective_from=eff,
                    allocation_percentage=100, priority=1, is_primary=True, status="active"))
        if backup_idx is not None:
            # Shared backup pool: secondary assignment (priority 2) so 365-day
            # single-resource brands stay covered on the primary's weekly off.
            for pcode in proc_codes:
                db.add(m.Assignment(
                    employee_id=employees[backup_idx].id, brand_id=b.id,
                    process_id=procs[pcode].id, effective_from=eff,
                    allocation_percentage=25, priority=2, is_primary=False, status="active"))
        return b

    for name, code, rule, pcodes, primary_idx, backup_idx in SINGLE_BRANDS:
        add_brand(name, code, rule, pcodes, [(primary_idx, pcodes)], backup_idx)

    for name, code, assignments, rule in MULTI_BRANDS:
        pcodes = sorted({pc for _, pcs in assignments for pc in pcs})
        add_brand(name, code, rule, pcodes, assignments)

    # --- Shared backup pool (employees 26-35): secondary assignments so that
    # every single-employee process stays covered on the primary's weekly off /
    # leave days. Each (brand, process) gets 2 backups with different off days,
    # guaranteeing at least one available backup on any weekday. ---
    backup_pool = employees[26:36]
    pairs = []
    for b in brand_by_code.values():
        covs = db.query(m.CoverageRequirement).filter(
            m.CoverageRequirement.brand_id == b.id).all()
        for c in covs:
            pairs.append((b.id, c.process_id))
    for pair_idx, (b_id, p_id) in enumerate(pairs):
        # pick 2 backups (rotated across the pool) whose fixed off days differ
        rotated = backup_pool[pair_idx % len(backup_pool):] + backup_pool[:pair_idx % len(backup_pool)]
        chosen = []
        for cand in rotated:
            off_day = cand.preferred_weekly_off
            if all(off_day != c.preferred_weekly_off for c in chosen):
                chosen.append(cand)
            if len(chosen) == 2:
                break
        for cand in chosen:
            db.add(m.Assignment(
                employee_id=cand.id, brand_id=b_id, process_id=p_id,
                effective_from=eff, allocation_percentage=25, priority=2,
                is_primary=False, status="active"))

    # CraftCorner CS requires 2 staff/day (Scenario C)
    db.add(m.CoverageRequirement(
        brand_id=brand_by_code["CRFT"].id, process_id=procs["CS"].id,
        minimum_staff=2, effective_from=eff))

    # One brand with per-process calendars: Nova Living CS 7-day, ACC Sundays off
    db.add(m.OperatingCalendar(
        brand_id=brand_by_code["NOVA"].id, process_id=procs["ACC"].id,
        calendar_name="Nova Living ACC (Sundays off)",
        operating_rule="sundays_holidays_off", effective_from=eff))

    # --- Weekly offs: fixed off = preferred day; a few flexible offs ---
    for i, e in enumerate(employees):
        db.add(m.WeeklyOff(employee_id=e.id, day_of_week=i % 7,
                            effective_from=eff, is_fixed=True, priority=1))
        if i % 4 == 0:
            db.add(m.WeeklyOff(employee_id=e.id, day_of_week=(i + 3) % 7,
                                effective_from=eff, is_fixed=False, priority=2))

    # --- Holidays ---
    for hname, hdate, bcode in HOLIDAYS_2026:
        db.add(m.PublicHoliday(holiday_name=hname, holiday_date=hdate,
                               brand_id=brand_by_code[bcode].id if bcode else None))

    # --- Leaves: approved (multi-resource staff → feasible) + pending (single-resource → demo) ---
    db.add(m.Leave(employee_id=employees[16].id, start_date=date(2026, 1, 12),
                   end_date=date(2026, 1, 14), leave_type="planned", status="approved",
                   reason="Family function"))
    db.add(m.Leave(employee_id=employees[21].id, start_date=date(2026, 1, 19),
                   end_date=date(2026, 1, 20), leave_type="planned", status="approved",
                   reason="Medical appointment"))
    db.add(m.Leave(employee_id=employees[0].id, start_date=date(2026, 1, 21),
                   end_date=date(2026, 1, 22), leave_type="planned", status="pending",
                   reason="Personal work — approve to see infeasibility diagnostics"))
    db.add(m.Leave(employee_id=employees[3].id, start_date=date(2026, 1, 26),
                   end_date=date(2026, 1, 26), leave_type="planned", status="pending",
                   reason="Travel"))

    # --- Comp-offs ---
    for idx in (5, 12, 19, 26, 33):
        db.add(m.CompOff(employee_id=employees[idx].id, earned_date=date(2025, 12, 20),
                         available_date=date(2026, 1, 1), expiry_date=date(2026, 3, 31),
                         status="available"))
    db.add(m.CompOff(employee_id=employees[7].id, earned_date=date(2025, 11, 15),
                     available_date=date(2025, 12, 1), expiry_date=date(2026, 2, 28),
                     status="consumed"))

    # --- Users (demo accounts) ---
    db.add(m.User(email="admin@datastraw.test", password_hash=hash_password("Admin123!"),
                  full_name="System Administrator", role="admin", employee_id=employees[0].id))
    db.add(m.User(email="manager@datastraw.test", password_hash=hash_password("Manager123!"),
                  full_name="Operations Manager", role="manager", employee_id=employees[1].id))
    db.add(m.User(email="lead@datastraw.test", password_hash=hash_password("Lead123!"),
                  full_name="Pod Lead", role="pod_lead", employee_id=employees[0].id))
    db.add(m.User(email="employee@datastraw.test", password_hash=hash_password("Employee123!"),
                  full_name="Team Member", role="employee", employee_id=employees[2].id))

    db.commit()
    print(f"Seeded: {len(employees)} employees, {len(pods)} pods, "
          f"{len(brand_by_code)} brands, {len(procs)} processes")
    db.close()


if __name__ == "__main__":
    seed()
