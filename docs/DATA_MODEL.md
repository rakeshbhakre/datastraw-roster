# Data Model — DATASTRAW Smart Roster

All tables use surrogate `id` PKs plus human codes where useful. FKs enforced. Indexes on (employee, date), (brand, process, date), (roster, date). Timestamps `created_at/updated_at` (UTC). Money: none. Timezone: `Asia/Kolkata` default for calendars (configurable per calendar).

## 1. `users` — login accounts
`id, email (unique), password_hash, full_name, role [admin|manager|pod_lead|employee], employee_id (FK, nullable), is_active, created_at`

## 2. `employees`
`id, employee_code (unique, e.g. DS-001), full_name, email (unique), phone, pod_id (FK), employment_status [active|inactive|archived], joining_date, max_daily_workload (max processes/day, default 2), max_weekly_workload (max working days/week, default 6), preferred_weekly_off (0=Mon..6=Sun, nullable), created_at, updated_at`

## 3. `pods`
`id, pod_name, pod_lead_employee_id (FK employees, nullable), description, status [active|inactive], created_at`

## 4. `brands`
`id, brand_name, brand_code (unique), description, status [active|inactive], created_at`

## 5. `processes`
`id, process_name, process_code (unique: CS, ACC, RET, NDR, …), description, status [active|inactive]`
Fully configurable — the four examples are seed data, not code constants.

## 6. `assignments` (employee ↔ brand ↔ process, many-to-many)
`id, employee_id (FK), brand_id (FK), process_id (FK), effective_from, effective_until (nullable=open), allocation_percentage (default 100), priority (1=primary), is_primary, status [active|inactive]`
Unique active triple per effective window. Eligibility = active assignment covering the roster date + active employee.

## 7. `operating_calendars` (brand/process operating days)
`id, brand_id (FK), process_id (FK, nullable=brand default), calendar_name, operating_rule [seven_day|daily_except_holidays|sundays_holidays_off|custom], custom_off_weekdays (JSON list, for custom), timezone, effective_from, effective_until, status`
Resolution: process-specific calendar overrides brand default. `is_operating(brand, process, date, holidays)` is the single source of truth used by scheduler + validator.

## 8. `coverage_requirements`
`id, brand_id (FK), process_id (FK), day_of_week (nullable; null = all days), specific_date (nullable; overrides), minimum_staff (default 1), maximum_staff (nullable), required_workload (nullable), effective_from, effective_until, priority, status`
Resolution for a date: specific_date > day_of_week > brand-process default (min 1 on operating days).

## 9. `availability` (per-employee per-date overrides)
`id, employee_id (FK), date, availability_status [available|unavailable|partial], start_time, end_time, reason`
Unique (employee, date).

## 10. `weekly_offs`
`id, employee_id (FK), day_of_week (0=Mon..6=Sun), effective_from, effective_until, is_fixed (true=hard constraint; false=preference), priority`
Fixed offs are hard constraints; flexible offs are soft preferences.

## 11. `leaves`
`id, employee_id (FK), start_date, end_date, leave_type [planned|comp_off|unplanned], status [pending|approved|rejected|cancelled], reason, approved_by (FK users), created_at`
Approved = hard unavailability. Pending = visible warning only, never blocks scheduling.

## 12. `comp_offs`
`id, employee_id (FK), earned_date, available_date, expiry_date, status [available|consumed|expired|cancelled], approved_by, consumed_leave_id (FK, nullable)`
Consumption is transactional: `available → consumed` exactly once (unique constraint + status check in transaction).

## 13. `public_holidays`
`id, holiday_name, holiday_date, region (default 'IN'), brand_id (FK, nullable=company-wide), description`
Unique (name, date, brand).

## 14. `rosters`
`id, month (1-12), year, status [draft|generated|needs_review|approved|published|archived], generated_at, generated_by (FK users), version (int, increments on regenerate), solver_status [optimal|feasible|infeasible|unknown|not_run], published_at, created_at`

## 15. `roster_assignments`
`id, roster_id (FK), employee_id (FK), brand_id (FK), process_id (FK), work_date, shift_start, shift_end, assignment_status [working|weekly_off|leave|holiday|unavailable|not_required], allocation_percentage, is_locked (bool — preserved on regenerate), created_at`
One row per employee × date for every employee in scope (so off/leave states are explicit), plus working rows per (employee, brand, process, date).

## 16. `conflicts`
`id, roster_id (FK), employee_id (FK, nullable), brand_id (FK, nullable), process_id (FK, nullable), conflict_date, conflict_type [coverage_gap|availability|leave|weekly_off|calendar|capacity|overlap|eligibility|workload], severity [critical|warning|info], description, suggested_resolution, resolution_status [open|resolved|acknowledged], created_at`

## 17. `audit_logs`
`id, user_id (FK), action, entity_type, entity_id, details (JSON), created_at`
Written for: employee/assignment/leave/calendar changes, roster generation, manual edits, approvals, publication.

## Key relationships
- Employee → Pod (many-to-one); Pod → Lead (one designated employee).
- Employee ↔ Brand ↔ Process via `assignments` (the allocation graph the solver traverses).
- Brand/Process → Calendars + Coverage (operating rules).
- Roster → Assignments + Conflicts (a roster is a frozen, versioned snapshot).
- Leave/CompOff/WeeklyOff/Availability/Holiday → solver inputs (hard or soft per type).

## Seed distribution (deterministic, `seed.py`, seed=42)
36 employees, 5 pods (5 leads), 20 brands: 16 single-resource (80%), 4 multi-resource (2–3 employees, incl. one shared-process pair and one 2-person coverage process), 6 processes, 3 calendar archetypes + 1 brand with per-process calendars, 8 public holidays, approved + pending leaves, comp-offs, varied weekly-off patterns, 1 deliberately understaffed brand (diagnostics demo), 1 shared backup pool.
