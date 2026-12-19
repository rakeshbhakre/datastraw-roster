# Assumptions

Every assumption below is configurable in the UI/DB — none is baked into code as an irreversible rule.

1. **Working week:** Monday–Sunday. `day_of_week` uses 0=Monday … 6=Sunday everywhere.
2. **Shift model:** Day-level rostering. `shift_start/shift_end` exist on roster assignments (default 09:00–18:00) but overlap/rest rules operate at day granularity unless shift times are configured per assignment. Multi-process same-day work is allowed up to `max_daily_workload` (default 2 processes/day).
3. **Weekly capacity:** Default max 6 working days per ISO week (`max_weekly_workload`), configurable per employee.
4. **Coverage default:** On operating days, minimum staff defaults to 1 per (brand, process) unless a coverage requirement says otherwise. Non-operating days require 0.
5. **Holidays:** Company-wide by default; brand-specific holidays override. A holiday only closes a process if its calendar says so (365-day processes still operate).
6. **Leaves:** Only `approved` leaves block scheduling. `pending` leaves surface as warnings. Comp-off consumption requires an `available` comp-off and creates a linked approved leave.
7. **Weekly offs:** `is_fixed=true` = hard constraint; `false` = preference. Every employee should have ≥1 weekly off pattern; the solver balances offs fairly (soft).
8. **Single-resource fragility:** By design, a single-resource brand with no backup assignment is infeasible on the employee's off/leave days if the process operates that day. The seed includes a shared backup pool so most such cases resolve; one brand is deliberately left without backup to demonstrate diagnostics.
9. **Timezone:** `Asia/Kolkata` default (configurable per calendar). All dates are calendar dates, not timestamps.
10. **Auth:** Single-tenant demo. Roles: admin / manager / pod_lead / employee. Pod leads can view their pod; only admin/manager can generate/publish rosters. Demo accounts are seeded (see README).
11. **Solver limits:** 12s time limit (kept under the frontend gateway's 30s proxy timeout; easy months prove optimality in ~1s), default workers. Month scope only (no cross-month optimisation). Locked assignments persist across regenerations until unlocked.
12. **Exports:** CSV + XLSX generated server-side from roster assignments. Google Sheets export is future work.
13. **AI:** Conflict explanations are deterministic templates. An optional LLM rephrasing hook is stubbed behind an env flag and is never required for correctness.
14. **Data:** All seed names/brands are fictional. Seed is deterministic (fixed seed) so reviewers see identical data on every run.
