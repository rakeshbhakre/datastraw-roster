# Architecture — DATASTRAW Smart Roster

## System overview
```
Browser (Next.js App Router, TypeScript, Tailwind)
   │  HTTPS / REST (JSON, JWT Bearer)
   ▼
FastAPI backend (Python) ──► PostgreSQL (Supabase in prod; SQLite for local dev)
   ├── Auth & RBAC (JWT, bcrypt)
   ├── Org CRUD (employees, pods, brands, processes, assignments, calendars, coverage)
   ├── Availability domain (leaves, comp-offs, weekly offs, holidays, availability)
   ├── Scheduling engine (OR-Tools CP-SAT) — separate module
   ├── Independent validator — separate module (never trusts solver output)
   ├── Change-impact / backup recommender (deterministic rules)
   ├── Roster lifecycle (draft → generated → needs_review → approved → published → archived)
   ├── Reports + CSV/XLSX export
   └── Audit log (every mutation, who/when)
```

## Design principles
1. **Scheduler ≠ validator.** Generation uses CP-SAT; publication requires the independent validator to pass with zero critical issues. A roster with critical violations cannot be published (enforced server-side).
2. **Deterministic core, optional AI.** No LLM in the scheduling path. Conflict explanations are rule-based templates; an optional LLM hook can rephrase them but can never invent eligibility.
3. **Sparse model.** CP-SAT variables are created only for eligible (employee, brand, process, date) tuples — active assignment + active employee + operating day. This keeps a 36-employee × 20-brand month solvable in seconds.
4. **Configurable rules.** Operating calendars, coverage minima, weekly offs, capacities are data, not code. New brands/processes/pods require no code change.
5. **Transactional writes.** Roster generation, manual edits and change application run in DB transactions; audit rows are written in the same transaction.

## Backend modules (`backend/app/`)
| Module | Responsibility |
|---|---|
| `database.py` | Engine/session; `DATABASE_URL` (Postgres in prod, SQLite local) |
| `models.py` | SQLAlchemy ORM — 16 entities (see DATA_MODEL.md) |
| `schemas.py` | Pydantic request/response models (validation at the edge) |
| `auth.py` | JWT issue/verify, bcrypt hashing, role guard (`require_role`) |
| `scheduler.py` | CP-SAT model build → solve → assignments + diagnostics |
| `validator.py` | Independent re-check of every hard constraint + report |
| `impact.py` | Change simulation + backup candidate ranking |
| `seed.py` | Deterministic demo dataset (fixed seed, reproducible) |
| `routers/` | `org.py` (employees/pods/brands/processes/assignments), `availability.py` (leaves/comp-offs/offs/holidays/calendars/coverage), `roster.py` (generate/validate/approve/publish/edit/impact/export), `reports.py`, `auth_router.py` |

## Frontend (`frontend/`)
Next.js App Router + TypeScript + Tailwind CSS + Lucide icons. Sidebar shell (Overview, Roster, Employees, Pods, Brands, Processes, Resource Allocation, Leaves & Availability, Holidays, Coverage, Conflicts, Reports, Settings). All data via REST; no hardcoded assignments. Roster calendar implements all five views (company/pod/brand/process/employee) with filters and month navigation. Charts are derived from API data (coverage %, workload bars).

## API conventions
- Base: `/api` on backend. JSON everywhere except exports (`/api/rosters/{id}/export?format=csv|xlsx`).
- Auth: `Authorization: Bearer <JWT>`; login at `POST /api/auth/login`.
- Errors: `{ "detail": "..." }` with proper HTTP codes (401/403/404/409/422). Roster infeasibility returns 200 with `solver_status: "infeasible"` + diagnostics (it is a valid business outcome, not a server error).
- Pagination: `?skip=&limit=` on list endpoints.

## Security
- Passwords: bcrypt. JWT signed with `SECRET_KEY` env var. Roles: admin, manager, pod_lead, employee (server-side checks on every mutating endpoint).
- CORS allowlist via `CORS_ORIGINS` env var. No service-role keys in frontend. `.env` never committed; `.env.example` has placeholders only.
- Supabase Postgres: app connects as a restricted role; RLS can be enabled per-table in prod (documented in README).

## Scaling note (assessment Q7)
Doubling team/brands: sparse CP-SAT model scales roughly linearly in eligible tuples; add per-pod decomposition (solve pods independently, then reconcile shared employees), DB indexes already cover (brand, process, date); move solver to a background worker with job queue when generation exceeds ~30s. See README Q7.
