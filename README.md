# DATASTRAW — Smart Roster

Constraint-optimised workforce rostering for operations teams. Monthly rosters are
generated with **Google OR-Tools CP-SAT**, independently re-validated against every
hard business rule, and only then approved and published through a gated workflow.

Built for the **DATASTRAW AI + Tech Internship Assessment** — Smart Roster Management
System (≥30 employees, multi-pod/brand/process operations, ~80% single-resource
brands, configurable calendars and coverage, five roster views, manual editing,
change impact, conflict diagnostics, exports, audit logs).

---

## 1. Product overview

An operations manager can:

- Manage employees, pods, pod leads, brands, processes and resource allocations.
- Configure operating calendars (7-day, daily-except-holidays, Sundays+holidays-off,
  custom), coverage requirements (per brand × process, per weekday or date),
  weekly offs, leaves, comp-offs and public holidays.
- Generate a monthly roster with CP-SAT, see the exact solver outcome
  (`optimal` / `feasible` / `infeasible` / `unknown`) with per-slot diagnostics.
- Inspect the roster in five views (month calendar, by employee, by brand,
  by process, by pod), filter it, and edit cells manually with immediate
  revalidation.
- Simulate leave/availability changes, see affected brands/processes/dates and
  ranked, **validated** backup recommendations.
- Approve and publish only rosters that pass independent validation with zero
  critical violations; export CSV/Excel; audit every change.

### Demo login (seeded)

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@datastraw.test` | `Admin123!` |
| Operations Manager | `manager@datastraw.test` | `Manager123!` |
| Pod Lead | `lead@datastraw.test` | `Lead123!` |
| Employee | `employee@datastraw.test` | `Employee123!` |

### Demo dataset (deterministic, `seed.py`, random.seed 42)

36 employees · 5 pods · 20 brands (16 single-resource + 4 multi-resource = 80%
single-resource) · 6 processes (CS, ACC, Retention, NDR, QA, Sales Ops) ·
brand-level and process-level calendars · company + brand holidays · approved,
pending and rejected leaves · comp-offs · shared backup pool with rotated
secondary assignments.

---

## 2. Problem statement

Operations teams that run brand-facing processes (customer support, abandoned-cart
conversions, retention, NDR management…) must guarantee minimum daily coverage per
brand × process while honouring employee constraints (weekly offs, approved leave,
explicit unavailability, workload caps) and business constraints (brand operating
calendars, holidays, assignment eligibility). Doing this by hand in spreadsheets
does not scale, silently produces understaffed days, and offers no audit trail.
Smart Roster turns those rules into a constraint model, solves it deterministically,
validates the result independently, and blocks publication of any roster with
critical violations.

---

## 3. Technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS, Lucide icons |
| Backend | Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2 |
| Scheduling | Google OR-Tools CP-SAT (`ortools`) |
| Database | SQLite (local/dev, file `backend/roster.db`), PostgreSQL via `DATABASE_URL` (production — Supabase-ready) |
| Auth | JWT (HS256) + bcrypt password hashing, role-based access control |
| Exports | CSV (stdlib), Excel (openpyxl) |
| Tests | Pytest + FastAPI TestClient (30 tests), Playwright Chromium E2E (10 checks) |

Pinned dependencies: `backend/requirements.txt`, `frontend/package.json`.

---

## 4. Architecture

```
┌──────────────────────────────┐        ┌─────────────────────────────────────┐
│  Next.js frontend (port 3000)│        │  FastAPI backend (port 8000)        │
│  app/(app)/*  13 pages       │ /api/* │  routers: auth, org, availability,  │
│  lib/api.ts → relative URLs  │───────▶│        roster, reports              │
│  (Next rewrites proxy to     │ proxy  │  domain.py  – shared rule engine    │
│   API_URL)                   │        │  scheduler.py – CP-SAT generator    │
└──────────────────────────────┘        │  validator.py – independent checks  │
                                        │  impact.py   – change simulation    │
                                        └──────────────┬──────────────────────┘
                                                       │ SQLAlchemy
                                                ┌──────▼──────┐
                                                │ SQLite /    │
                                                │ PostgreSQL  │
                                                └─────────────┘
```

Key separation of concerns (assessment §Scheduling/Validation):

- **`domain.Rules`** — single source of truth for calendars, coverage, leave,
  weekly-off, availability and assignment rules. Preloads rule tables once and
  answers in memory (used by scheduler, validator, impact and reports so all three
  agree — and so validation of a 1,300-row roster runs in ~0.2 s).
- **`scheduler.solve_month`** — builds the CP-SAT model; never touches the DB for
  rule logic (uses `Rules`), returns assignments + diagnostics + stats. Never
  writes conflicts itself except generation-time coverage diagnostics.
- **`validator.validate_roster`** — re-derives every constraint from the database
  **without trusting solver output**; its findings are persisted as conflicts and
  gate publishing.
- **`impact.simulate_change`** — read-only simulation with ranked backup
  recommendations; the apply endpoint revalidates before committing.

Detailed design: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md),
[`docs/SCHEDULING_LOGIC.md`](docs/SCHEDULING_LOGIC.md),
[`docs/DATA_MODEL.md`](docs/DATA_MODEL.md),
[`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md) (traceability matrix R1–R10),
[`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md),
[`docs/TEST_PLAN.md`](docs/TEST_PLAN.md),
[`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md).

---

## 5. Database design

17 tables (see `docs/DATA_MODEL.md` for full column lists and ER description):

`users, pods, employees, brands, processes, assignments, operating_calendars,
coverage_requirements, availability, weekly_offs, leaves, comp_offs,
public_holidays, rosters, roster_assignments, conflicts, audit_logs`

Notable modelling decisions:

- **Employees ↔ brands ↔ processes** is a many-to-many through `assignments`
  (`effective_from/effective_until`, `allocation_percentage`, `priority`,
  `is_primary`) — an employee can serve several brands/processes; a brand can have
  one dedicated employee (16/20) or several (4/20), plus a shared backup pool
  (employees 26–35 hold rotated secondary assignments).
- **Calendars** resolve process-specific → brand-default, scoped by effective
  window; operating days of a *process* are independent of *employee* availability.
- **Coverage** supports default / day-of-week / specific-date requirements with
  min/max staffing and effective windows.
- **Rosters** are versioned; published rosters become read-only; conflicts and
  audit logs reference `roster_id`.
- Indexes on date/employee/brand/process/roster columns used by hot queries;
  all multi-write operations (generate, publish, apply-change) run inside
  transactions.

Local dev uses SQLite (`Base.metadata.create_all` on startup). For Postgres,
set `DATABASE_URL=postgresql://…` — schema is portable SQLAlchemy (no SQLite-only
types); migrations can be added with Alembic (documented as a production step).

---

## 6. Scheduling algorithm

### Decision variables

Binary `x[e, b, p, d] = 1` iff employee *e* works brand *b*, process *p* on date *d*.
Variables are created **only for eligible tuples**: active assignment covering *d*,
active employee, brand×process in demand scope (`has_demand`), process operating
on *d*, employee not blocked (approved leave / fixed weekly off / explicit
unavailability). ~3,700 variables for a 31-day month with 36 employees.

### Hard constraints (never sacrificed)

| # | Constraint | Implementation |
|---|---|---|
| H1 | Approved leave | no variable for blocked days |
| H2 | Fixed weekly off | no variable on the off day (effective-window aware) |
| H3 | Explicit unavailability | no variable |
| H4 | Operating calendar | no variable on closed days (process-level override of brand default; holidays per calendar rule — 7-day brands keep working on holidays) |
| H5 | Minimum coverage | `Σ_e x[e,b,p,d] ≥ required_staff(b,p,d)` for every required slot |
| H6 | Assignment eligibility | variables only for active assignments covering *d* |
| H7 | Daily workload cap | `Σ_{b,p} x[e,b,p,d] ≤ max_daily_workload` |
| H8 | Weekly workload cap | distinct working days per ISO week ≤ `max_weekly_workload` |
| H9 | Duplicate rows | at most one row per (e, b, p, d) |
| H10 | One row per employee/day slot structure | implicit via variable definition + capacity |
| H11 | Locked assignments | fixed variables during regenerate (manual lock preserved) |
| H12 | Demand scoping | no demand generated for out-of-scope brand×process pairs |

A required slot with **zero eligible variables** returns `infeasible` with a full
diagnostic (date, brand, process, required, eligible count, block-reason histogram,
suggested action) instead of silently skipping the constraint.

### Soft constraints (weighted objective, all configurable in `scheduler.py`)

preferred weekly off (30) · workload balance across employees (25) ·
off-day fairness (20) · avoid long consecutive runs (15) · churn vs previous
roster (10). Statuses map honestly: `optimal` (proven), `feasible` (time-limited
best solution), `infeasible`, `unknown` — a timeout is never displayed as optimal.

Solver time limit: **12 s** (kept comfortably under the frontend gateway timeout;
easy months prove optimality in ~1 s).

### Diagnostics example

```
2026-01-15 · MediNest / NDR · required 2 · eligible 1 · blocked: approved_leave ×1
→ "All eligible employee(s) are blocked (approved leave ×1). Add a backup
   assignment for this brand/process or move the leave."
```

---

## 7. Independent validation

`validator.py` re-derives everything from the DB (it does not read solver state):

coverage gaps · approved-leave violations · fixed-weekly-off violations ·
explicit-unavailability violations · calendar violations (closed day) ·
eligibility violations (no covering assignment) · daily capacity · duplicates ·
weekly workload · pending-leave overlap (warning) — each with severity
(critical / warning / info), date, employee/brand/process, explanation and a
suggested action.

**Publish gate:** `POST /rosters/{id}/publish` returns `409` unless the latest
validation has `critical == 0`. Validation findings are persisted as `conflicts`
(replacing prior findings for that roster so stale issues can never linger) and
surface in the Conflict Centre with filters (severity, brand, process, employee,
status) and a bulk **revalidate** action.

---

## 8. Change management

`POST /rosters/{id}/simulate-change` (read-only) takes `{employee_id, change_type:
leave|unavailable, start_date, end_date}` and returns:

1. every roster row of that employee in the window (brand, process, date),
2. which rows stay untouched (**unaffected assignments are preserved**),
3. for each affected (brand, process, date): current vs required staffing,
4. backup recommendations — eligible employees (active assignment, in demand
   scope) with per-candidate: availability, block reason, workload that week,
   overlap check, and whether they are already rostered that day — validated by
   the same rules the solver uses; no backup is invented when none exists.

`POST /rosters/{id}/apply-change` runs the simulation, persists a change record
(and applies the leave when requested), revalidates the roster, writes an audit
entry, and returns the new validation summary. Partial regeneration is achieved
by manual cell edits + revalidation; full regeneration is an explicit action that
preserves locked rows.

---

## 9. Features checklist (assessment mapping)

| Area | Where | Notes |
|---|---|---|
| Auth + RBAC | `/login`, JWT, `require_role` | admin / manager / pod_lead / employee; enforced server-side (verified: employee → 403 on writes) |
| Dashboard | `/dashboard` | live counts, coverage %, current roster, pending leaves, holidays, recent audit activity |
| Employees | `/employees` | search, filters, create/edit/archive/restore, workload caps, preferred off |
| Pods | `/pods` | directory, lead, members, counts |
| Brands | `/brands` | directory + detail (processes, employees, calendars, coverage), single/multi badges |
| Processes | `/processes` | directory + detail (brands, employees, coverage) |
| Resource allocation | `/allocation` | assign/reassign/remove, priority, allocation %, effective dates, pod filter |
| Leaves & availability | `/leaves` | request/approve/reject, availability marks, weekly-off rules, comp-off grant/consume |
| Holidays | `/holidays` | company-wide vs brand-specific, add/delete |
| Coverage & calendars | `/coverage` | min/max staff per dow/date, 4 calendar rules, process-level override |
| Roster generator | `/roster` | month/year/pod/brand scope, staffing preview, generate, solver outcome + diagnostics |
| Five roster views | `/roster/[id]` | month · employee · brand · process · pod, filters, conflict rings |
| Manual editing | cell click | status change, reassign, lock — immediate revalidation, published = read-only |
| Conflict centre | `/conflicts` | severity/type/brand/process/employee/status filters, resolve, bulk revalidate |
| Reports | `/reports` | coverage, workload, weekly-off fairness, utilisation + Excel export |
| Exports | roster + reports | CSV & multi-sheet XLSX |
| Audit logs | roster tab + `/api/audit-logs` | who/what/when for generate, edits, approve, publish, revalidate |
| Settings | `/settings` | account, environment health, scheduling weights snapshot |

Every figure shown comes from the database via the API — there are no hardcoded
assignments or fake statistics in the frontend.

---

## 10. Setup instructions

### Prerequisites

Python 3.11+ (tested on 3.13), Node 18+ (tested on 20).

### Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 -m app.seed          # deterministic demo data (resets dev DB)
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev                  # http://localhost:3000 (proxies /api → :8000)
```

For a production build:

```bash
npm run build && API_URL=http://localhost:8000 npm run start
```

### Environment variables

| Variable | Where | Purpose | Example |
|---|---|---|---|
| `DATABASE_URL` | backend | Postgres DSN (omit → SQLite file) | `postgresql://user:pass@host:5432/roster` |
| `JWT_SECRET` | backend | JWT signing secret | long random string |
| `CORS_ORIGINS` | backend | comma-separated allowed origins | `http://localhost:3000` |
| `API_URL` | frontend (server) | backend base URL for the `/api` rewrite | `http://localhost:8000` |
| `NEXT_PUBLIC_API_URL` | frontend (build) | absolute API URL if not using the proxy | `https://api.example.com` |

`.env.example` contains placeholders only — never commit `.env`.

### Database

- Dev: SQLite file created automatically (`backend/roster.db`).
- Seed: `python3 -m app.seed` (idempotent reset of demo data — dev only).
- Production: set `DATABASE_URL` to PostgreSQL (Supabase) before starting;
  schema is created by SQLAlchemy on boot. Recommended production step: add
  Alembic migrations (`alembic init`, autogenerate from models) — noted as a
  hardening item in `docs/IMPLEMENTATION_PLAN.md`.

---

## 11. Testing

```bash
# Backend unit + integration tests — 30 passed
cd backend && python3 -m pytest tests/ -q

# Browser end-to-end smoke (Playwright) — 10/10 passed
cd frontend && npm run e2e          # requires the app running on :3000
```

**Last recorded results:** `30 passed` (pytest, ~9 s) · `10/10 checks passed`
(Playwright Chromium: login → dashboard stats → employee directory → roster
detail → all five views switch → validation banner → conflict centre →
reports with real data → leaves → logout).

pytest coverage includes:

- **Calendars** (7-day, holidays-off, Sundays-off, process override, custom
  weeks, dow/date-specific coverage, no phantom demand outside effective windows)
- **Availability** (approved vs pending leave, fixed vs flexible offs,
  explicit unavailability, comp-off consume-once, holiday scoping)
- **Scheduler edge cases A–G** from the assessment: sole-resource employee on
  leave → infeasible + explained; one-of-three unavailable → only that process
  flagged; 2-person coverage needs both; independent Sunday calendars; same-day
  multi-process within/over capacity; insufficient staffing explained;
  change-impact preserves unaffected rows and only recommends real backups
- **Validator** catches injected coverage/leave/off/capacity violations; clean
  rosters pass; publish gate blocks critical rosters (409)
- **API integration** (auth, RBAC 403s, CRUD, leave approve/reject, full
  roster lifecycle generate→validate→approve→publish, CSV/XLSX exports,
  infeasible publish blocked)

Run the app and click through: login → dashboard → generate → five views →
cell edit → conflicts → reports → export.

---

## 12. Deployment

> **Status: DEPLOYED and live-verified on 2026-12-20.**
>
> - **App (frontend):** https://datastraw-smart-roster-web.vercel.app
> - **API (backend):** https://datastraw-smart-roster-api.vercel.app
> - **Database:** Supabase Postgres (free tier, EU-Ireland), seeded with the
>   demo dataset (36 employees · 5 pods · 20 brands · 6 processes · holidays ·
>   leaves · comp-offs · 4 demo accounts).

### Live topology

1. **Database — Supabase (Postgres)**
   - Connection string stored as `DATABASE_URL` in the backend project's
     env vars (encrypted).
   - Driver note: the URL must use the explicit `postgresql+psycopg2://`
     scheme — SQLAlchemy 2.1 maps a bare `postgresql://` to psycopg v3, which
     is not a dependency of this app.
   - Schema auto-creates on first boot (`Base.metadata.create_all`); demo data
     is loaded with `cd backend && DATABASE_URL=<url> python3 -m app.seed`.
2. **Backend — Vercel (Python runtime, FastAPI preset)**
   - Project root `backend/`: `.python-version` pins 3.13, `.vercelignore`
     keeps local artifacts out of the bundle, `backend/Dockerfile` is retained
     for any container platform.
   - Env: `DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGINS=https://datastraw-smart-roster-web.vercel.app`.
   - Build installs `requirements.txt` (bundle ≈ 242 MB, inside the 500 MB
     limit); the runtime serves the `app.main:app` ASGI object directly
     (300 s / 2 GB function limits vs. the 12 s CP-SAT time budget).
3. **Frontend — Vercel (Next.js)**
   - Project root `frontend/`; env `API_URL=https://datastraw-smart-roster-api.vercel.app`
     is consumed by `next.config.js` rewrites, so `/api/*` is proxied
     server-side and the browser only ever talks to one origin.
4. **Verified live from the public frontend URL (2026-12-20):**
   `/api/health` → 200 · demo login → JWT · 36 employees · dashboard ·
   generate Jan-2026 → `feasible` (3,742 variables, 0 diagnostics) ·
   validation → `critical: 0, publishable: true` · approve → publish ·
   manual-edit / cell-PATCH / apply-change / approve / re-publish all → 409
   on the published roster · CSV + XLSX exports · reports endpoints ·
   CORS preflight allowed from the web origin · pytest 30/30.

### Why not Render / Hugging Face?

Deployment began per the original Render plan, but Render's API requires a
card on file for account verification (HTTP 402) and Hugging Face now requires
a PRO subscription for Docker Spaces (HTTP 402). Both were abandoned before
any service was created. Vercel (already hosting the frontend) supports
FastAPI natively on the free Hobby plan, so the backend was deployed there
instead; `render.yaml` is retained as a ready blueprint for accounts that
pass Render's verification.

Security notes for production: strong `JWT_SECRET`, Postgres roles/least
privilege, never expose the Supabase service-role key to the frontend, keep
CORS restricted to the frontend origin, secrets only via platform env vars
(all three are set as env vars on the live deployment; the two secrets are
stored encrypted).

---

## 13. Answers to the eight assessment questions

### Q1 — How did you model employees, brands, processes, pods and their relationships?

Five first-class entities with explicit relations (`docs/DATA_MODEL.md`):

- **Pods** 1→N **Employees** (`employees.pod_id`), each pod has one designated
  lead (`pods.pod_lead_employee_id` → employees).
- **Employees ↔ Brands ↔ Processes** is a many-to-many join table `assignments`
  with `effective_from/effective_until`, `allocation_percentage`, `priority`,
  `is_primary`, `status` — so one employee can cover several brands and
  processes, several employees can share one brand×process, and every
  relationship is editable through the Resource Allocation UI.
- **Brands and Processes are independent dimension tables** (not enums), each
  with `status`; processes are fully configurable (seed ships CS, ACC,
  Retention, NDR, QA, Sales Ops).
- **Calendars** hang off (brand, process?) — a process-specific calendar
  overrides the brand default within its effective window; **coverage
  requirements** hang off (brand, process) with optional day-of-week or
  specific-date rows. Employees additionally own weekly offs, availability,
  leaves, comp-offs; rosters reference all of them by id with audit logging.

### Q2 — How does the system generate a roster and does it satisfy the required constraints?

`POST /api/rosters/generate` builds a CP-SAT model (`scheduler.py`): binary
variables only for eligible (employee, brand, process, date) tuples; hard
constraints for leave, fixed offs, unavailability, calendars/holidays, minimum
coverage per required slot, assignment eligibility, daily/weekly workload caps,
duplicates and locked rows; a weighted soft objective (preferred offs, workload
balance, fairness, consecutive-day avoidance, churn). The solver returns
`optimal | feasible | infeasible | unknown` — with per-slot diagnostics when
infeasible (which date/brand/process, required vs eligible, block-reason
histogram, suggested action).

Satisfaction is then **verified independently**: `validator.py` re-derives all
constraints from the database (never from solver state) and produces a
severity-rated report persisted as conflicts. Publishing is refused (HTTP 409)
while any critical violation exists — so a roster can only be published when an
independent check confirms coverage, leave, offs, calendars, eligibility and
capacity all hold.

### Q3 — Single-resource brands vs multi-employee brands

The seed creates 20 brands: **16 with exactly one dedicated employee (80%)** and
4 with two/three employees, plus a shared backup pool (employees 26–35) that
carries rotated *secondary* assignments across brands so backups exist without
breaking the single-primary pattern. Mechanically the system does not special-case
single-resource brands: coverage demand is per brand×process, eligibility comes
from assignments, and the solver treats a sole employee like any other eligible
variable — the difference shows up in the *diagnostics* (a solo brand has exactly
one eligible variable per slot, so any block immediately surfaces as infeasible
with `eligible: 1 → blocked by …`), and in backup recommendations (the pool is
ranked by eligibility, availability and workload).

### Q4 — What happens when the sole employee assigned to a brand becomes unavailable?

1. The block (approved leave / explicit unavailability / fixed off) removes that
   employee's variables for the affected dates.
2. If another **eligible** employee exists (backup-pool assignment covering the
   brand×process), the solver reassigns the slot — soft objective prefers the
   primary but never violates hard rules.
3. If **no eligible backup exists**, generation for that month returns
   `infeasible` with diagnostics naming the exact date/brand/process, required
   vs eligible counts and the block reason — and **no roster is stored as
   successful**; publishing stays blocked.
4. The manager sees the same story earlier via change impact:
   `simulate-change` lists the affected rows, the affected brands/processes/
   dates, and either validated backup candidates (availability, workload, overlap
   checked) or an explicit "no eligible backup" result — plus concrete actions
   (create an assignment, move the leave, reduce coverage). Unaffected rows are
   untouched.
5. This exact scenario is a regression test (Scenario A in
   `tests/test_scheduler.py`).

### Q5 — Conflicting requirements / insufficient staffing

Handled in three layers:

- **At generation:** infeasibility is a first-class outcome. Every required slot
  with zero available eligible employees produces a diagnostic (date, brand,
  process, required, eligible, blocked-by histogram, suggested resolution). The
  response is `solver_status: "infeasible"`, status stays `draft`, and nothing
  is marked successful.
- **At validation:** the independent validator classifies issues as critical /
  warning / info with explanations and suggested actions — coverage gaps,
  leave/off/calendar/eligibility violations, capacity and duplicate problems.
- **In the Conflict Centre:** all persisted conflicts are filterable
  (severity, brand, process, employee, status), resolvable, and revalidatable in
  bulk. The publish gate mechanically refuses rosters with open critical issues,
  so conflicting requirements can never ship as a "published" roster — they must
  be resolved (add backup, adjust coverage, move leave) first.

### Q6 — What is automated vs under human control? Why?

**Automated:** constraint modelling, solving, hard-rule enforcement, soft-rule
optimisation, independent revalidation, conflict classification, impact
simulation, backup ranking, audit capture, exports.

**Human-controlled:** creating/editing master data (employees, assignments,
calendars, coverage), approving/rejecting leaves, granting comp-offs, choosing
generation scope (month/pod/brands), manual cell edits and locks, resolving
conflicts, and the **approve → publish** decision.

**Why:** the solver is good at combinatorial search over thousands of binary
decisions, but business intent (who may be assigned which brand, whether a
coverage number is right, whether a leave should be approved) is a management
decision with context the model does not have. The design principle is
*automate the search, gate the commitment* — machines propose, validation
checks, humans publish. It also matches the assessment's requirement that
invalid rosters can never be published without a person seeing the diagnostics.

### Q7 — What changes if team and brand count double (72 employees, 40 brands)?

- **Model size:** variables scale roughly linearly with eligible tuples
  (~3.7k → ~7.5k for a month) — CP-SAT handles this comfortably; solve time is
  expected to stay in the low seconds with the current 12 s limit (easy months
  solve in ~1 s today). If it degrades: shard generation by pod, tighten the
  eligible-tuple filter, or raise the time limit behind a job queue.
- **Database:** SQLite (dev) → PostgreSQL (already supported via `DATABASE_URL`)
  with connection pooling; the hot-path rule engine preloads rule tables once
  per request, so per-row query cost does not grow with roster size; add Alembic
  migrations and consider read replicas for reporting.
- **API/UI:** endpoints are paginated/filterable; the roster grid already
  virtualises by filter (pod/brand/process/employee) — at double size we would
  add windowing for the employee×date grid and background job execution for
  generation with progress polling (the UI already distinguishes
  running/outcome states).
- **Validation:** currently ~0.2 s per roster thanks to the preloaded rule
  cache; it scales with rows, not queries.
- **Operations:** more conflicts/audit volume → the conflict centre and audit
  log already paginate; seed/backup-pool patterns scale unchanged.

### Q8 — What would you improve with one additional week?

1. **Alembic migrations + CI** (schema versioning, pytest + build on every push).
2. **Playwright end-to-end suite** covering the 15 browser flows in
   `docs/TEST_PLAN.md` (login, CRUD, generation, editing, conflict resolution,
   publish, export) running against a seeded CI database.
3. **Partial regeneration:** currently manual edits + full regenerate; a real
   "regenerate only affected brand×process×dates" mode using locked rows as
   anchors, with before/after diff UI.
4. **Background generation** (queue + progress events) so the UI shows a live
   progress bar instead of a blocking solve, enabling larger time limits.
5. **Postgres row-level security** and per-pod data scoping for pod-lead roles.
6. **Notification hooks** (email/Slack) on infeasible generation and new
   critical conflicts.
7. **Polish:** virtualised roster grid for very large teams, saved filter
   presets, roster version comparison view (diff v(n) vs v(n+1)).

---

## 14. Known limitations

- **Free-tier hosting:** the live deployment (§12) runs on Vercel's Hobby
  plan + Supabase's free tier — functions cold-start after idle (seconds) and
  both are subject to the providers' free-tier limits; no uptime SLA is
  implied.
- SQLite is the default local database; production should use PostgreSQL
  (supported via `DATABASE_URL`; Alembic migrations still to be added).
- Same-day multi-process work is modelled through daily workload caps and
  one-row-per-(employee, brand, process, date) — start/end times exist on the
  schema but shift-overlap/rest-period rules (H11 in the assessment) are only
  enforced when shift times are configured; the seed does not configure shifts,
  so overlap rules are latent.
- AI-assisted explanations (assessment optional item) are intentionally omitted:
  all explanations here are deterministic rule-based text generated from the
  actual diagnostic data (no LLM is used anywhere, per the assessment's
  "CP-SAT primary, LLM never the generator" rule).
- Pod-lead role currently has read access plus leave-request capabilities scoped
  like a manager-lite; per-pod row-level filtering is a future hardening step.
- Demo dataset emails use the reserved `.test` domain (login accepts them by
  design).

## 15. Future improvements

See Q8 above; additionally: alternative-roster comparison, drag-and-drop roster
editing, org-wide utilisation forecasting, Google Sheets export integration,
and webhook-based audit event streaming.

---

## 16. Submission notes

- **Approach/architecture note:** [`docs/APPROACH.md`](docs/APPROACH.md)
- **Requirements traceability:** [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md)
- **Repository:** https://github.com/rakeshbhakre/datastraw-roster
  (`.env` is git-ignored; `.env.example` holds placeholders only).
- **Public URL:** https://datastraw-smart-roster-web.vercel.app — deployed
  and verified end-to-end through the public URL on 2026-12-20 (login →
  generate → validate → approve → publish → read-only gate → exports;
  details in §12).
