"""SQLAlchemy ORM models — 17 tables (see docs/DATA_MODEL.md)."""
from sqlalchemy import (
    JSON, Boolean, Column, Date, DateTime, ForeignKey, Integer, String,
    Text, Time, UniqueConstraint, func,
)
from sqlalchemy.orm import relationship

from .database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(20), default="employee")  # admin|manager|pod_lead|employee
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())


class Pod(Base):
    __tablename__ = "pods"
    id = Column(Integer, primary_key=True)
    pod_name = Column(String(255), nullable=False)
    pod_lead_employee_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    description = Column(Text, default="")
    status = Column(String(20), default="active")
    created_at = Column(DateTime, server_default=func.now())
    employees = relationship("Employee", foreign_keys="Employee.pod_id", back_populates="pod")


class Employee(Base):
    __tablename__ = "employees"
    id = Column(Integer, primary_key=True)
    employee_code = Column(String(20), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    phone = Column(String(30), nullable=True)
    pod_id = Column(Integer, ForeignKey("pods.id"), nullable=True, index=True)
    employment_status = Column(String(20), default="active")  # active|inactive|archived
    joining_date = Column(Date, nullable=True)
    max_daily_workload = Column(Integer, default=2)
    max_weekly_workload = Column(Integer, default=6)
    preferred_weekly_off = Column(Integer, nullable=True)  # 0=Mon..6=Sun
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    pod = relationship("Pod", foreign_keys="Employee.pod_id", back_populates="employees")


class Brand(Base):
    __tablename__ = "brands"
    id = Column(Integer, primary_key=True)
    brand_name = Column(String(255), nullable=False)
    brand_code = Column(String(20), unique=True, nullable=False, index=True)
    description = Column(Text, default="")
    status = Column(String(20), default="active")
    created_at = Column(DateTime, server_default=func.now())


class Process(Base):
    __tablename__ = "processes"
    id = Column(Integer, primary_key=True)
    process_name = Column(String(255), nullable=False)
    process_code = Column(String(20), unique=True, nullable=False, index=True)
    description = Column(Text, default="")
    status = Column(String(20), default="active")


class Assignment(Base):
    __tablename__ = "assignments"
    id = Column(Integer, primary_key=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=False, index=True)
    process_id = Column(Integer, ForeignKey("processes.id"), nullable=False, index=True)
    effective_from = Column(Date, nullable=False)
    effective_until = Column(Date, nullable=True)
    allocation_percentage = Column(Integer, default=100)
    priority = Column(Integer, default=1)
    is_primary = Column(Boolean, default=True)
    status = Column(String(20), default="active")
    created_at = Column(DateTime, server_default=func.now())


class OperatingCalendar(Base):
    __tablename__ = "operating_calendars"
    id = Column(Integer, primary_key=True)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=False, index=True)
    process_id = Column(Integer, ForeignKey("processes.id"), nullable=True)  # null = brand default
    calendar_name = Column(String(255), nullable=False)
    operating_rule = Column(String(30), default="seven_day")
    # seven_day | daily_except_holidays | sundays_holidays_off | custom
    custom_off_weekdays = Column(JSON, default=list)
    timezone = Column(String(50), default="Asia/Kolkata")
    effective_from = Column(Date, nullable=False)
    effective_until = Column(Date, nullable=True)
    status = Column(String(20), default="active")


class CoverageRequirement(Base):
    __tablename__ = "coverage_requirements"
    id = Column(Integer, primary_key=True)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=False, index=True)
    process_id = Column(Integer, ForeignKey("processes.id"), nullable=False, index=True)
    day_of_week = Column(Integer, nullable=True)  # null = all days
    specific_date = Column(Date, nullable=True)
    minimum_staff = Column(Integer, default=1)
    maximum_staff = Column(Integer, nullable=True)
    required_workload = Column(Integer, nullable=True)
    effective_from = Column(Date, nullable=False)
    effective_until = Column(Date, nullable=True)
    priority = Column(Integer, default=1)
    status = Column(String(20), default="active")


class Availability(Base):
    __tablename__ = "availability"
    id = Column(Integer, primary_key=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    availability_status = Column(String(20), default="available")  # available|unavailable|partial
    start_time = Column(Time, nullable=True)
    end_time = Column(Time, nullable=True)
    reason = Column(Text, default="")
    __table_args__ = (UniqueConstraint("employee_id", "date", name="uq_availability_emp_date"),)


class WeeklyOff(Base):
    __tablename__ = "weekly_offs"
    id = Column(Integer, primary_key=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    day_of_week = Column(Integer, nullable=False)  # 0=Mon..6=Sun
    effective_from = Column(Date, nullable=False)
    effective_until = Column(Date, nullable=True)
    is_fixed = Column(Boolean, default=True)
    priority = Column(Integer, default=1)


class Leave(Base):
    __tablename__ = "leaves"
    id = Column(Integer, primary_key=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    start_date = Column(Date, nullable=False, index=True)
    end_date = Column(Date, nullable=False)
    leave_type = Column(String(20), default="planned")  # planned|comp_off|unplanned
    status = Column(String(20), default="pending")  # pending|approved|rejected|cancelled
    reason = Column(Text, default="")
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class CompOff(Base):
    __tablename__ = "comp_offs"
    id = Column(Integer, primary_key=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    earned_date = Column(Date, nullable=False)
    available_date = Column(Date, nullable=False)
    expiry_date = Column(Date, nullable=True)
    status = Column(String(20), default="available")  # available|consumed|expired|cancelled
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    consumed_leave_id = Column(Integer, ForeignKey("leaves.id"), nullable=True)


class PublicHoliday(Base):
    __tablename__ = "public_holidays"
    id = Column(Integer, primary_key=True)
    holiday_name = Column(String(255), nullable=False)
    holiday_date = Column(Date, nullable=False, index=True)
    region = Column(String(50), default="IN")
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)  # null = company-wide
    description = Column(Text, default="")


class Roster(Base):
    __tablename__ = "rosters"
    id = Column(Integer, primary_key=True)
    month = Column(Integer, nullable=False)
    year = Column(Integer, nullable=False)
    status = Column(String(20), default="draft")
    # draft|generated|needs_review|approved|published|archived
    generated_at = Column(DateTime, nullable=True)
    generated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    version = Column(Integer, default=1)
    solver_status = Column(String(20), default="not_run")
    # optimal|feasible|infeasible|unknown|not_run
    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class RosterAssignment(Base):
    __tablename__ = "roster_assignments"
    id = Column(Integer, primary_key=True)
    roster_id = Column(Integer, ForeignKey("rosters.id"), nullable=False, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)
    process_id = Column(Integer, ForeignKey("processes.id"), nullable=True)
    work_date = Column(Date, nullable=False, index=True)
    shift_start = Column(Time, nullable=True)
    shift_end = Column(Time, nullable=True)
    assignment_status = Column(String(20), default="working")
    # working|weekly_off|leave|holiday|unavailable|not_required
    allocation_percentage = Column(Integer, default=100)
    is_locked = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())
    __table_args__ = (
        UniqueConstraint("roster_id", "employee_id", "brand_id", "process_id", "work_date",
                         name="uq_roster_assignment"),
    )


class Conflict(Base):
    __tablename__ = "conflicts"
    id = Column(Integer, primary_key=True)
    roster_id = Column(Integer, ForeignKey("rosters.id"), nullable=False, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)
    process_id = Column(Integer, ForeignKey("processes.id"), nullable=True)
    conflict_date = Column(Date, nullable=True, index=True)
    conflict_type = Column(String(30), default="coverage_gap")
    severity = Column(String(10), default="critical")  # critical|warning|info
    description = Column(Text, default="")
    suggested_resolution = Column(Text, default="")
    resolution_status = Column(String(20), default="open")  # open|resolved|acknowledged
    created_at = Column(DateTime, server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    entity_type = Column(String(50), default="")
    entity_id = Column(Integer, nullable=True)
    details = Column(JSON, default=dict)
    created_at = Column(DateTime, server_default=func.now(), index=True)
