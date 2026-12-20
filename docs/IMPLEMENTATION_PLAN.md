# Implementation Plan

## Stages (each independently verifiable)
- [x] S0 — Read PDF (7 pp.), extract requirements, write docs (REQUIREMENTS/ARCHITECTURE/DATA_MODEL/SCHEDULING_LOGIC/ASSUMPTIONS/IMPLEMENTATION_PLAN/TEST_PLAN).
- [x] S1 — Backend scaffold: FastAPI + SQLAlchemy + Pydantic; DB models (17 tables); auth (JWT + bcrypt + RBAC); health endpoint.
- [x] S2 — Org APIs: employees, pods, brands, processes, assignments (full CRUD + filters + pagination).
- [x] S3 — Availability APIs: calendars, coverage, availability, weekly offs, leaves (+approve/reject), comp-offs, holidays.
- [x] S4 — Deterministic seed: 36 employees / 5 pods / 20 brands (16 single + 4 multi) / 6 processes / calendars / holidays / leaves / comp-offs.
- [x] S5 — CP-SAT scheduler (H1–H12 hard, weighted soft objective, infeasibility diagnostics).
- [x] S6 — Independent validator + publish gate (409 on critical issues).
- [x] S7 — Roster lifecycle APIs: generate, list/get, validate, approve, publish, regenerate, manual edit (with revalidation), simulate/apply change, export CSV/XLSX.
- [x] S8 — Reports APIs (coverage, workload, weekly offs, utilisation) + conflicts API + audit log.
- [x] S9 — Tests: unit (calendars, offs, holidays, leaves, comp-offs, coverage, capacity, solver feasible/infeasible, validator, impact) + API integration. Run green.
- [x] S10 — Frontend: Next.js App Router + TS + Tailwind + Lucide. Shell + login + dashboard + all modules + 5 roster views + generator + conflicts + reports.
- [x] S11 — End-to-end verification: seed → login → generate roster → validate → edit → publish → export (API + browser preview).
- [x] S12 — Public deployment (Supabase + Vercel ×2): **live and verified 2026-12-20** — frontend https://datastraw-smart-roster-web.vercel.app · API https://datastraw-smart-roster-api.vercel.app · topology, env vars and the verification log in README §12. (Render/HF were abandoned on their HTTP 402 card/PRO gates; no service was created there.)
- [x] S13 — README (incl. 8 assessment answers) + submission approach note.

## Acceptance mapping (PDF §3 + master prompt Part 19)
R1/R2 → seed + org APIs (verified by tests + dashboard counts). R3/R4 → calendars + coverage APIs + `is_operating` unit tests. R5/R6 → scheduler + diagnostics tests (Scenarios A–G in TEST_PLAN). R7 → validator + conflicts API. R8 → frontend calendar views. R9 → manual-edit endpoint with revalidation. R10 → simulate/apply-change endpoints + tests.

## Honest status
- Local app: fully functional and tested (see TEST_PLAN for results).
- Public URL / GitHub: delivered — repo https://github.com/rakeshbhakre/datastraw-roster and live app https://datastraw-smart-roster-web.vercel.app (API: https://datastraw-smart-roster-api.vercel.app). Every URL here was verified with real HTTP requests.
