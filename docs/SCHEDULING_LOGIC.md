# Scheduling Logic — CP-SAT Engine

## Decision variables
Binary `x[e,b,p,d] = 1` iff employee `e` works brand `b`, process `p`, on date `d`.
Variables are created **only** for eligible tuples:
- assignment `(e,b,p)` active and covering `d`,
- employee `e` active,
- process `p` operates on `d` (calendar resolution),
- `d` in the requested month.
This sparsity is what keeps the model small (typically a few thousand variables for a 36-employee month).

## Hard constraints (never sacrificed for the objective)
| # | Constraint | Enforcement |
|---|---|---|
| H1 | Availability | No variable if `availability.status=unavailable` on `d` |
| H2 | Approved leave | No variable if approved leave covers `d` (pending leave ignored) |
| H3 | Fixed weekly off | No variable if fixed weekly off matches `dow(d)` |
| H4 | Public holidays | No variable if process closed on holiday per its calendar |
| H5 | Operating calendar | No variable on non-operating days (process calendar overrides brand default) |
| H6 | Minimum coverage | `Σ_e x[e,b,p,d] ≥ minimum_staff(b,p,d)` for every required (b,p,d) |
| H7 | Eligibility | Variables exist only for active assignments (see above) |
| H8 | Overlap / daily capacity | `Σ_{b,p} x[e,b,p,d] ≤ max_daily_workload(e)` — same-day multi-process work allowed up to capacity; genuine overload rejected |
| H9 | Weekly capacity | `Σ_d 1[employee works d] ≤ max_weekly_workload(e)` per ISO week |
| H10 | Validity | Assignment effective window + employment status checked at variable creation |
| H11 | Rest | Configurable minimum rest between consecutive working days is represented via weekly-capacity + consecutive-day soft penalty; shift-time rest applies when `shift_start/end` are configured (documented limitation: seed uses day-level shifts) |
| H12 | Locked commitments | `is_locked` assignments from the previous roster version are fixed (`x=1`) unless explicitly unlocked |

## Soft constraints (weighted objective, minimised)
1. **Preferred weekly off missed** (weight 10) — flexible offs + `preferred_weekly_off`.
2. **Workload imbalance** (weight 3) — minimise max-min working days across employees (via deviation variables).
3. **Unfair weekly-off distribution** (weight 5) — penalise employees with zero offs in the month.
4. **Consecutive working days** (weight 2) — penalise runs > 6 days.
5. **Churn vs previous roster** (weight 4) — penalise assignments that differ from the last published/generated roster (stability).
Weights live in `scheduler.WEIGHTS` and are configurable in one place.

## Solver outcomes
- `OPTIMAL` / `FEASIBLE` → assignments persisted, validator runs, roster → `generated` (or `needs_review` if warnings).
- `INFEASIBLE` → **no roster is published**. Diagnostics are computed per unsatisfied (b,p,d): required staff, eligible employees, and why each eligible employee is blocked (leave / fixed off / unavailable / ineligible / capacity). Roster saved as `draft` with `solver_status=infeasible` + open critical conflicts.
- `UNKNOWN`/timeout → same handling as infeasible, labelled honestly. Time limit 12s (configurable) — deliberately below the frontend proxy's 30s gateway timeout so a hard month can never surface as a gateway 500.

## Conflict explanations (deterministic, no LLM required)
Each diagnostic names: date, brand, process, required vs available, blocking reasons with counts, and a concrete manager action (e.g. "Approve backup assignment for X", "Add coverage requirement exception", "Approve leave only if backup exists"). If no backup exists, the system says so — it never invents one.

## Independent validator (`validator.py`)
Re-derives everything from the DB (not from solver internals): coverage per (b,p,d), availability, approved leaves, fixed offs, holidays, calendars, eligibility, daily/weekly capacity, locked commitments, duplicates. Output: per-issue severity (critical/warning/info), date, employee/brand/process, explanation, suggested action. **Publish gate:** `POST /rosters/{id}/publish` re-runs the validator and returns 409 if any critical issue is open.

## Change impact (`impact.py`)
`simulate-change` (employee unavailable / leave approved / weekly-off change): finds affected roster assignments → affected (b,p,d) → recomputes coverage → ranks backups (eligible + available + capacity headroom + same pod first) → returns before/after plan without writing. `apply-change` writes transactionally + audits. Unaffected assignments are never touched (partial regeneration).

## Worked example — single-resource brand
Brand B has one employee E handling CS+ACC, both operating daily. E takes approved leave on the 14th. H2 removes all of E's variables on the 14th → H6 unsatisfiable for (B,CS,14) and (B,ACC,14) → solver INFEASIBLE → diagnostics list both gaps, name E's leave as the cause, and list backup candidates (employees with an active assignment to B, or none). The draft roster is saved with critical conflicts; publish is blocked. The manager can add a backup assignment and regenerate — only the affected dates change.
