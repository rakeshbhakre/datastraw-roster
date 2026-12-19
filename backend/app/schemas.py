"""Pydantic request/response schemas (validation at the API edge)."""
from datetime import date, time
from typing import Any, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    employee_id: Optional[int] = None
    is_active: bool = True

    class Config:
        from_attributes = True


class EmployeeIn(BaseModel):
    employee_code: str
    full_name: str
    email: str
    phone: Optional[str] = None
    pod_id: Optional[int] = None
    employment_status: str = "active"
    joining_date: Optional[date] = None
    max_daily_workload: int = 2
    max_weekly_workload: int = 6
    preferred_weekly_off: Optional[int] = None


class EmployeeUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    pod_id: Optional[int] = None
    employment_status: Optional[str] = None
    max_daily_workload: Optional[int] = None
    max_weekly_workload: Optional[int] = None
    preferred_weekly_off: Optional[int] = None


class PodIn(BaseModel):
    pod_name: str
    pod_lead_employee_id: Optional[int] = None
    description: str = ""
    status: str = "active"


class BrandIn(BaseModel):
    brand_name: str
    brand_code: str
    description: str = ""
    status: str = "active"


class ProcessIn(BaseModel):
    process_name: str
    process_code: str
    description: str = ""
    status: str = "active"


class AssignmentIn(BaseModel):
    employee_id: int
    brand_id: int
    process_id: int
    effective_from: date
    effective_until: Optional[date] = None
    allocation_percentage: int = 100
    priority: int = 1
    is_primary: bool = True
    status: str = "active"


class CalendarIn(BaseModel):
    brand_id: int
    process_id: Optional[int] = None
    calendar_name: str
    operating_rule: str = "seven_day"
    custom_off_weekdays: list[int] = []
    timezone: str = "Asia/Kolkata"
    effective_from: date
    effective_until: Optional[date] = None
    status: str = "active"


class CoverageIn(BaseModel):
    brand_id: int
    process_id: int
    day_of_week: Optional[int] = None
    specific_date: Optional[date] = None
    minimum_staff: int = 1
    maximum_staff: Optional[int] = None
    required_workload: Optional[int] = None
    effective_from: date
    effective_until: Optional[date] = None
    priority: int = 1
    status: str = "active"


class AvailabilityIn(BaseModel):
    employee_id: int
    date: date
    availability_status: str = "available"
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    reason: str = ""


class WeeklyOffIn(BaseModel):
    employee_id: int
    day_of_week: int = Field(ge=0, le=6)
    effective_from: date
    effective_until: Optional[date] = None
    is_fixed: bool = True
    priority: int = 1


class LeaveIn(BaseModel):
    employee_id: int
    start_date: date
    end_date: date
    leave_type: str = "planned"
    reason: str = ""


class CompOffIn(BaseModel):
    employee_id: int
    earned_date: date
    available_date: date
    expiry_date: Optional[date] = None
    status: str = "available"


class HolidayIn(BaseModel):
    holiday_name: str
    holiday_date: date
    region: str = "IN"
    brand_id: Optional[int] = None
    description: str = ""


class GenerateRequest(BaseModel):
    month: int = Field(ge=1, le=12)
    year: int = Field(ge=2024, le=2035)
    pod_ids: Optional[list[int]] = None
    brand_ids: Optional[list[int]] = None
    time_limit_seconds: int = 30


class ManualEditIn(BaseModel):
    assignment_id: int
    action: str  # reassign|remove|lock|unlock|add
    employee_id: Optional[int] = None
    brand_id: Optional[int] = None
    process_id: Optional[int] = None
    work_date: Optional[date] = None


class SimulateChangeIn(BaseModel):
    employee_id: int
    change_type: str  # unavailable|leave|weekly_off
    start_date: date
    end_date: date
    day_of_week: Optional[int] = None


class ApplyChangeIn(BaseModel):
    employee_id: int
    change_type: str
    start_date: date
    end_date: date
    day_of_week: Optional[int] = None
    replacements: list[dict[str, Any]] = []
