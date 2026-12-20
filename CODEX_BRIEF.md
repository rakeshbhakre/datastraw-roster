# CODEX WORKING BRIEF — Smart Roster Enhancement Backlog

> **Single source of truth for AI-assisted development.** Read this file end-to-end
> before writing any code. Written 2026-12-21. Repository:
> `https://github.com/rakeshbhakre/datastraw-roster`

---

## 0. How to use this brief

- **Audience:** coding agent (Codex) + human reviewer (Rakesh).
- **Workflow:** pick **one** task from §4 → read the relevant code first →
  implement the smallest coherent change → run tests → update docs → stop for
  human review. Never batch multiple tasks into one commit.
- **Git policy:** the human performs `git commit` / `git push`. The agent may
  stage changes and propose commit messages (style in §3). Never run destructive
  git commands, never force-push, never touch `.git` config.
- **Definition of done:** every task must satisfy §5 before it is considered complete.

---

## 1. Project snapshot (context you cannot skip)

### 1.1 What this is

A **Smart Roster Management System** built for the DATASTRAW AI+Tech internship
assessment. It generates **monthly workforce rosters** for a customer-support /
e-commerce operations org using **Google OR-Tools CP-SAT** as the primary
scheduler, with an **independent validator** that blocks publishing rosters with
critical violations. Constraint optimisation correctness ranks above dashboard
polish.

### 1.2 Tech stack

| Layer | Technology | Notes |
|---|---|---|
| Backend | Python 3.13, FastAPI, SQLAlchemy 2.x, Pydantic v2 | `backend/` |
| Scheduler | OR-Tools CP-SAT, `time_limit_seconds ≤ 12` | `backend/app/scheduler.py` |
| Auth | PyJWT (HS256) + bcrypt, role gate `require_role` | `backend/app/auth.py` |
| DB (local) | SQLite default (`sqlite:///./datastraw.db`) | dev only |
| DB (live) | Supabase Postgres | `DATABASE_URL` env |
| Frontend | Next.js 14 App Router, TypeScript, Tailwind, Lucide | `frontend/` |
| Proxy | `next.config.js` rewrites `/api/*` → `API_URL` (server-side) | browser never calls the backend cross-origin |
| Tests | pytest (backend), Playwright smoke (frontend) | see §1.5 |
| Hosting | Vercel ×2 (projects `datastraw-smart-roster-api`, `datastraw-smart-roster-web`) | deploy in §3 |

### 1.3 Repository map

```
README.md                 # main deliverable: setup, architecture, 8 assessment
                          # answers, §12 live deployment log, §14 limitations, §15 future
NEXT_STEPS.md             # human checklist (sync/commit/submit)
docs/                     # REQUIREMENTS, ARCHITECTURE, DATA_MODEL, SCHEDULING_LOGIC,
                          # ASSUMPTIONS, IMPLEMENTATION_PLAN, TEST_PLAN, APPROACH
backend/
  app/main.py             # FastAPI entry: CORS (env CORS_ORIGINS), create_all, routers
  app/database.py         # engine from DATABASE_URL
  app/models.py           # SQLAlchemy models (Employee, Brand, Process, Pod, Roster,
                          # RosterAssignment, Conflict, Leave, CompOff, WeeklyOff,
                          # PublicHoliday, OperatingCalendar, CoverageRequirement, AuditLog, User, ...)
  app/schemas.py          # Pydantic (GenerateRequest, ManualEditIn, RowEditIn,
                          # SimulateChangeIn, ApplyChangeIn, ...)
  app/auth.py             # JWT issue/verify, require_role("admin","manager"...)
  app/domain.py           # calendar/coverage rules, has_demand(), audit helper
  app/scheduler.py        # CP-SAT solve_month() — the core engine
  app/validator.py        # INDEPENDENT validator.validate_roster(db, roster) -> issues
  app/impact.py           # simulate_change / apply-change logic
  app/seed.py             # deterministic seed (random.seed(42)) — ONE-SHOT, not idempotent
  app/routers/            # auth_router, org, availability, roster, reports
  tests/                  # 6 files, baseline 30 tests
  Dockerfile, .python-version, .vercelignore, requirements.txt, .env.example
frontend/
  app/(app)/…             # pages: dashboard, employees, brands, processes, pods,
                          # coverage, allocation, roster, roster/[id], conflicts,
                          # reports, leaves, holidays, settings
  app/login/              # login page
  lib/api.ts              # fetch wrapper (note: GET /employees returns {total, items})
  e2e/smoke.mjs           # Playwright smoke, baseline 10 checks
render.yaml               # Render blueprint (alternative hosting; unused)
```

### 1.4 Runtime facts & invariants (verify against code, don't guess)

- **Scale:** 36 employees · 5 pods · 20 brands (16 single-resource = 80%) ·
  6 processes · ~1,655 assignment rows per month · ~3,742 solver variables ·
  1,304 demand slots (Jan-2026 baseline).
- **Roster lifecycle:** `draft` → `generated` → `approved` → `published`
  (`needs_review` also accepted by approve/publish transitions).
  Regenerating a month creates a **new version row** (v1, v2, …); the published
  row is never overwritten.
- **Publish gate:** `POST /rosters/{id}/publish` re-validates; any `critical`
  issue → **409** with details.
- **Published = read-only:** `manual_edit` (POST …/edit), `patch_roster_row`
  (PATCH …/assignments/{id}), `apply_change`, `approve`, and re-`publish` all
  return **409** when `roster.status == "published"`. Do not weaken these guards.
- **Conflict severities:** `critical` (blocks publish) · `warning` (e.g. pending
  leave overlap) · `info`. Persisted in `conflicts` table; stale rows are cleared
  on each validation pass (`_validate_and_persist`).
- **Manual edit actions:** `reassign | remove | lock | unlock | add`
  (`ManualEditIn`), immediate revalidation in the response.
- **Roles:** `admin` > `manager` > `pod_lead` > `employee`. Writes require
  admin/manager; reads are authenticated. Demo logins: `admin@datastraw.test` /
  `Admin123!`, `manager@…` / `Manager123!`, `lead@…` / `Lead123!`,
  `employee@…` / `Employee123!`.
- **API surface (all under `/api`):** auth, org (employees/brands/processes/
  pods/calendars/coverage/assignments), availability, roster (generate, monthly,
  validation GET+POST, approve, publish, regenerate, edit, simulate-change,
  apply-change, conflicts, resolve, export `?format=csv|xlsx`, audit, PATCH row,
  conflicts revalidate), reports (dashboard, coverage, workload, weekly-offs,
  utilisation, employee-utilisation, export).
- **DATABASE_URL scheme:** must be `postgresql+psycopg2://…` — SQLAlchemy 2.1
  maps a bare `postgresql://` to psycopg v3, which is **not** a dependency of
  this app. `psycopg2-binary` is in requirements.
- **Seed is one-shot:** `cd backend && DATABASE_URL=<url> python3 -m app.seed`
  creates schema + data. Running it twice on a non-empty DB duplicates rows.
  (Add idempotency guards if you touch it.)

### 1.5 Test & verification commands

```bash
# Backend tests (baseline: 30 passed) — run before EVERY commit
cd backend && python3 -m pytest -q

# Frontend smoke (baseline: 10/10) — needs both servers running
#   terminal 1: cd backend && uvicorn app.main:app --port 8000
#   terminal 2: cd frontend && API_URL=http://localhost:8000 npm run dev
cd frontend && npm run e2e
```

### 1.6 Live deployment (change → test → redeploy)

- App: `https://datastraw-smart-roster-web.vercel.app` ·
  API: `https://datastraw-smart-roster-api.vercel.app`
- Redeploy backend: `cd backend && npx vercel@latest deploy --prod --token "$VERCEL_TOKEN"`
- Redeploy frontend: `cd frontend && npx vercel@latest deploy --prod --token "$VERCEL_TOKEN"`
- After a fresh clone, re-link first: `npx vercel link --yes --project <project-name> --token "$VERCEL_TOKEN"`
- Tokens live **outside the repo** (secure local store). Never commit them.
- **Only redeploy after tests pass and the human approves.**

---

## 2. Hard constraints (violations = rejected work)

1. **CP-SAT is the primary scheduler.** An LLM must never generate, assign, or
   mutate roster data. (An optional LLM *explainer* over existing diagnostics is
   allowed — task B5 — and nothing else.)
2. **The validator stays independent** of the scheduler (no shared decision
   logic) and must keep blocking publish on criticals.
3. **Published rosters stay read-only** — all mutation paths 409 (see §1.4).
4. **Every UI element binds to real API data.** No hardcoded assignments, no
   fake stats, no placeholder charts, no invented URLs.
5. **Business rules are configurable** (env/config, not hardcoded constants)
   and new assumptions go into `docs/ASSUMPTIONS.md`.
6. **No secrets in git** (`.env*` is ignored; `.env.example` placeholders only).
   Never delete database rows, rosters, or user data without explicit approval.
7. **Tests pass before every commit** (§1.5 baselines). New behavior requires
   new tests. Never weaken or delete an existing assertion to make a change pass.
8. **Solver time limit stays ≤ 12 s** (Vercel/proxy safety). Optimize with model
   design (sparsity, hints, symmetry breaking), never by raising the cap.
9. **Honest documentation only** — no fabricated results, metrics, or URLs;
   document limitations as they truly are.
10. **Incremental changes** — match existing patterns (router style, naming,
    response shapes). Don't rewrite working systems "while you're in there".

---

## 3. Standard workflow per task

1. Read `README.md` (esp. §12–15) + the docs listed in the task + the files listed.
2. Implement the smallest coherent change that satisfies the acceptance criteria.
3. Run `cd backend && python3 -m pytest -q` (and `npm run e2e` if UI changed).
   Baselines: **30 passed** / **10/10** — additions only, zero regressions.
4. Update the docs the task names (README, ASSUMPTIONS, SCHEDULING_LOGIC,
   TEST_PLAN…).
5. Stage changes and propose a commit message:
   `feat(scheduler): fairness terms in CP-SAT objective` /
   `fix(roster): published guard on apply-change` / `test(validator): rest-gap cases`.
6. Stop for human review. Deploy (§1.6) only on approval.

---

## 4. The backlog

Effort: **S** ≤ half day · **M** 1–2 days · **L** 3+ days.
Order = recommended priority. Do Phase A before B; C and D can interleave.

### Phase A — Credibility gaps (evaluators check these)

#### A1 — Alembic migrations + CI
- **Why:** README §14's top limitation; Q8.1 promise.
- **Files:** `backend/alembic/*` (new), `backend/alembic.ini`, `requirements.txt`,
  `.github/workflows/ci.yml` (new), `README.md`, `docs/IMPLEMENTATION_PLAN.md`.
- **Work:** init Alembic; autogenerate from `app/models.py`; make
  `alembic upgrade head` the documented schema path (keep `create_all` only for
  tests if needed); CI workflow: checkout → Python 3.13 → `pip install -r
  requirements.txt` → `pytest` (plus a `next build` job for `frontend/`).
- **Acceptance:** fresh DB via migrations has an identical schema to `create_all`
  (compare `information_schema`); pytest 30/30; CI badge/works on push; no
  business-logic edits; `.env.example` documents the migration step.

#### A2 — Database indexes
- **Why:** hot list/filter queries scale with row count.
- **Files:** `backend/app/models.py`, Alembic migration (from A1), maybe
  `docs/DATA_MODEL.md`.
- **Work:** indexes on `roster_assignments(roster_id, work_date)`,
  `roster_assignments(employee_id, work_date)`, `conflicts(roster_id)`,
  `conflicts(resolution_status)`, `audit_logs(created_at)` (confirm existing
  PK/FK coverage first — don't duplicate).
- **Acceptance:** migration applies clean; pytest green; a before/after
  `EXPLAIN ANALYZE` of the assignments list query noted in the PR description.

#### A3 — Activate H11 shift rules (close the "latent rules" gap)
- **Why:** README §14 admits shift-overlap/rest rules exist but the seed never
  configures shifts, so H11 is untested/latent.
- **Files:** `backend/app/seed.py`, `backend/app/validator.py`,
  `backend/app/models.py` (if shift fields need surfacing), `tests/test_validator.py`,
  `docs/SCHEDULING_LOGIC.md`, `README.md` §14.
- **Work:** define 2–3 shifts in the seed (start/end times, e.g. morning/
  evening/night); validator rules: (a) no overlapping shifts for one employee
  same day, (b) minimum rest gap between consecutive shifts (configurable,
  default ≥ 11 h), (c) max hours/day cap. All limits read from config/env.
- **Acceptance:** new unit tests prove each rule fires (construct an overlap →
  expect `critical`); config change alters the limit without code edits;
  pytest green; §14 wording updated from "latent" to enforced.

#### A4 — Auth hardening
- **Why:** production credibility; README-level polish.
- **Files:** `backend/app/auth.py`, `backend/app/routers/auth_router.py`,
  `backend/app/main.py`, `requirements.txt` (if adding `slowapi`),
  `docs/ASSUMPTIONS.md`, `README.md`.
- **Work:** rate-limit `/api/auth/login` (e.g. 5/min/IP); shorten access-token
  TTL (e.g. 8 h) and add a refresh endpoint (httpOnly cookie or rotating
  refresh token); document JWT revocation limits (stateless = no logout server-side).
- **Acceptance:** >5 rapid logins → 429; refresh flow tested end-to-end in
  pytest; frontend `lib/api.ts` handles refresh/401 without breaking the e2e.

### Phase B — Visible features (demo impact)

#### B1 — Roster version diff (API + UI)
- **Why:** Q8.7 promise; rosters are already versioned.
- **Files:** `backend/app/routers/roster.py` (+ maybe `schemas.py`),
  `frontend/app/(app)/roster/[id]/page.tsx` or a new `roster/diff` page,
  `frontend/lib/api.ts`, `tests/test_api.py`, README.
- **Work:** `GET /api/rosters/{id}/diff?against=<roster_id>` →
  `{added: [...], removed: [...], reassigned: [{date, brand, process, from, to}],
  unchanged_count}` (compare assignment rows by (date, brand, process)); UI:
  version picker + counts + table, all from the real endpoint.
- **Acceptance:** pytest covers a two-version scenario (generate v1 → publish →
  regenerate v2 → diff); UI renders only API data; pytest + e2e green.

#### B2 — Drag-and-drop roster editing
- **Why:** §15 promise; PATCH endpoint already exists with revalidation + 409s.
- **Files:** `frontend/app/(app)/roster/[id]/page.tsx`, `lib/api.ts`,
  `package.json` (add `dnd-kit` or use HTML5 DnD), e2e additions, README.
- **Work:** drag an employee cell onto another row/date → call the existing
  `PATCH /rosters/{id}/assignments/{aid}` with `employee_id` → optimistic UI +
  rollback on non-2xx (surface 409 "target employee already has a row" and
  published-read-only as toasts) → re-render returned validation summary.
- **Acceptance:** e2e gains a drag-edit happy path against a **draft** roster;
  published roster drag attempt shows the 409 message; no direct DB access from UI.

#### B3 — Saved filter presets + virtualised grid
- **Why:** Q8.7; months render ~1,655 rows.
- **Files:** roster view components, `lib/` helpers, README.
- **Work:** persist per-view filters (pod/brand/process/status/date) to
  localStorage with named presets; virtualise the grid (e.g. `@tanstack/react-virtual`)
  keeping keyboard nav working.
- **Acceptance:** presets survive reload; scrolling a full month stays smooth
  (no >1,000 DOM rows); e2e unchanged-green.

#### B4 — Notification webhooks
- **Why:** Q8.6 promise; S effort.
- **Files:** `backend/app/domain.py` or a `notify.py`, `main.py` (env),
  `.env.example`, `docs/ASSUMPTIONS.md`, tests.
- **Work:** on events `roster.publish`, `generation_infeasible`,
  `new_critical_conflict` → POST a small JSON payload to env `WEBHOOK_URL`
  (Slack-compatible `{text: ...}`), fire-and-forget with timeout, failures
  logged never raised; disable when env unset.
- **Acceptance:** pytest with a mocked HTTP transport asserts payload + that a
  failed webhook doesn't break the request; no webhook configured → zero behavior
  change.

#### B5 — LLM explain-assistant (assessment OPTIONAL bonus — strict rules)
- **Why:** README §14 says the optional "AI-assisted explanation" item was
  intentionally omitted; this adds it **within the rules**.
- **Files:** new `backend/app/routers/explain.py`, `main.py`, `auth.py`
  (role gate), frontend button on conflicts/roster detail, `.env.example`,
  README (§14 rewrite), `docs/ASSUMPTIONS.md`.
- **Work:** `POST /api/explain` takes an existing conflict/validation issue set
  (ids or roster id), builds a **deterministic context JSON** (descriptions,
  severities, dates, entities), sends it to an LLM (`OPENAI_API_KEY` env) with a
  system prompt: "explain only from the provided diagnostics; never invent
  data; never suggest assignments as final"; return the prose. Cache by issue
  hash. **The LLM output is display-only text — zero writes to the DB.**
- **Acceptance:** with no API key → 501 with a clear message (feature off);
  with key → response cites only provided fields (test with a fixture and a
  mocked LLM); RBAC: any authenticated role may read; pytest green;
  README documents cost/latency/limitations honestly.

### Phase C — Scheduling depth (the AI/optimisation talking points)

#### C1 — Warm-start CP-SAT with previous version
- **Why:** faster solves + month-over-month stability; small elegant diff.
- **Files:** `backend/app/scheduler.py`, `tests/test_scheduler.py`,
  `docs/SCHEDULING_LOGIC.md`.
- **Work:** load assignments of the latest prior version of the same month (or
  previous month) → `model.AddHint` for matching (employee, brand, process,
  date) variables; guard against hint-infeasibility (hints are soft).
- **Acceptance:** existing solver tests pass; solve wall-time ≤ baseline on the
  seed dataset (record both numbers); no change when no prior version exists.

#### C2 — Fairness terms in the objective
- **Why:** real rostering values fairness; currently `objective` is opaque.
- **Files:** `scheduler.py`, `SCHEDULING_LOGIC.md`, `tests/test_scheduler.py`,
  maybe a report endpoint for fairness stats.
- **Work:** soft penalties for (a) imbalance of undesirable shifts
  (Sundays/holidays/night) across employees, (b) consecutive-workday runs over
  a configurable cap, (c) weekly-off preference violations; weights via config.
- **Acceptance:** new test constructs an unfair scenario and asserts the penalty
  term appears / fairness metric improves vs. baseline run; 12 s cap respected;
  every generated roster still validates with 0 criticals on the seed data.

#### C3 — Skills matrix (employee × process eligibility)
- **Why:** only trained staff should be assigned to a process — real-world rule.
- **Files:** `models.py` (join table `employee_skills`), migration, `seed.py`
  (seed plausible skills), `scheduler.py` (eligibility domain filter),
  `validator.py` (critical on unskilled assignment), org router + UI (skills
  editor), tests, `DATA_MODEL.md`.
- **Work:** eligibility = intersection of calendar eligibility, workload caps
  **and** skill; unskilled manual assignment → validator critical.
- **Acceptance:** solver never emits an unskilled row (test over a full
  generate); manual unskilled edit → critical on revalidation; seed keeps
  feasibility (adjust seed skills so Jan-2026 still generates 0 criticals).

#### C4 — Partial regeneration (advanced; Q8.3)
- **Why:** regenerate only what changed; keep manual edits as anchors.
- **Files:** `scheduler.py`, `routers/roster.py` (`…/regenerate` extension),
  `schemas.py`, tests, `SCHEDULING_LOGIC.md`, README.
- **Work:** request `{month, year, scope: {brand_ids?, process_ids?, date_from?,
  date_to?}, keep_locked: bool}` → fix locked/existing-out-of-scope rows as
  hints/fixities, re-solve only free variables, bump version, diff-ready.
- **Acceptance:** out-of-scope rows byte-identical before/after (test);
  scoped solve faster than full solve on seed data; publish gate unchanged.

### Phase D — Platform & polish

#### D1 — Docker Compose local dev
`docker-compose.yml` at repo root: `db` (postgres:16), `backend` (build
`backend/`, wait-for-db, auto-seed behind `SEED_ON_BOOT=1` flag), `frontend`
(build `frontend/`, `API_URL=http://backend:8000`). **Acceptance:** fresh clone +
`docker compose up` yields a working login locally; README quickstart rewritten
around it; seed idempotency guarded (skip if data exists).

#### D2 — Monitoring, backups, status
Uptime checks on `/api/health` (document the monitor + badge in README);
structured request logging; documented weekly `pg_dump` backup procedure (or
Supabase scheduled export) with a restore drill note. **Acceptance:** badge
renders; backup command runs against the live DB from a docs snippet (dry-run
approved by human).

#### D3 — Pod-lead row-level scoping (Q8.5)
Backend: pod-lead sees only their pod's employees/roster rows (filter layer in
org/roster routers, tests for cross-pod 403/404). **Acceptance:** RBAC matrix
test extended: lead gets own-pod data only; manager/admin unchanged.

#### D4 — Google Sheets export (§15)
OAuth service-account or user-OAuth push of a roster to a sheet; credentials via
env only. **Acceptance:** e2e-ish test with mocked Google client; disabled when
env unset.

#### D5 — Webhook audit streaming (§15)
Mirror `audit_logs` rows to an optional `AUDIT_WEBHOOK_URL` (same pattern as B4).

#### D6 — Demand/utilisation forecasting (§15) — conditional
Only with **real or clearly-labelled synthetic** volume data (e.g. seeded daily
ticket counts with a documented generator). Must be labelled as illustrative;
never presented as measured business data. **Acceptance:** methodology +
synthetic-data disclosure in `docs/ASSUMPTIONS.md`.

---

## 5. Definition of done (global checklist for every task)

- [ ] `cd backend && python3 -m pytest -q` → green (baseline + new tests)
- [ ] If UI touched: `npm run e2e` → 10/10 (plus any new checks)
- [ ] New behavior has tests; no existing assertions weakened
- [ ] Config/constants per §2.5; assumptions appended to `docs/ASSUMPTIONS.md`
- [ ] Docs updated where the task says (README sections move only when true)
- [ ] No secrets, no fabricated data, no `.env*` staged
- [ ] Commit message proposed in the §3 style; human commits/pushes
- [ ] Live redeploy only after human approval (§1.6), then smoke-check
      `/api/health` + login on the public URL

---

## 6. Copy-paste starter prompts (one task at a time)

**A1 — Alembic + CI**
> Add Alembic to `backend/`: init, autogenerate from the existing SQLAlchemy
> models, and a GitHub Actions workflow that runs pytest on push (plus a
> `next build` job for frontend/). Acceptance: a fresh DB created via
> `alembic upgrade head` matches the `create_all` schema exactly; all 30
> existing tests pass unchanged; no business-logic edits; `.env.example`
> documents the migration step. Read CODEX_BRIEF.md §2–3 first.

**A3 — H11 shift rules**
> Make the dormant shift rules active: add 2–3 shift definitions to the seed,
> extend `validator.py` with overlap, minimum-rest-gap (configurable, default
> 11 h) and max-hours/day checks, add unit tests for each, update
> `docs/SCHEDULING_LOGIC.md` and README §14. Acceptance: pytest green; a
> deliberately overlapping assignment produces a `critical` conflict; limits
> change via config without code edits.

**B1 — Version diff**
> Add `GET /api/rosters/{id}/diff?against=<roster_id>` returning
> added/removed/reassigned rows between two roster versions, plus a frontend
> diff view (counts + table) rendered only from that endpoint. Acceptance: new
> pytest covering generate→publish→regenerate→diff; pytest + e2e green.

**C1+C2 — Warm start + fairness**
> Extend `scheduler.py`: (a) seed CP-SAT hints from the previous roster
> version's assignments, (b) soft-objective fairness terms for undesirable-shift
> balance and consecutive-workday caps (weights configurable). Keep
> `time_limit_seconds ≤ 12`. Acceptance: existing solver tests pass; new tests
> assert hint wiring and fairness penalty computation; solve time ≤ baseline on
> the seed dataset; generated roster still validates 0 criticals.

---

## 7. Suggested sequencing

| Sprint | Tasks | Outcome |
|---|---|---|
| 1 | A1 → A2 | CI green on every push; schema versioned |
| 2 | A3 → A4 | H11 enforced + tested; auth hardened |
| 3 | B1 → B2 | Diff view + drag-drop (demo highlights) |
| 4 | C1 → C2 | Measurable solver quality/speed gains |
| 5 | B4 → B5 or C3 | Notifications or the LLM-explainer bonus |
| rest | B3, D* | Polish as time allows |

**If only three things get done:** A1 (kills the biggest documented weakness),
A3 (turns an honest gap into a tested feature), B1+B2 (what a reviewer
actually sees).

---

*End of brief. Everything Codex needs is in this file + the repository itself.
If a task's acceptance criteria conflict with reality in the code, stop and ask
the human — do not invent behavior.*
