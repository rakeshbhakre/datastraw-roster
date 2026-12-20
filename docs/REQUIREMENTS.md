# Requirements — DATASTRAW Smart Roster Management System

Source: `Datastraw AI+Tech Internship Assessment.pdf` (7 pages, deadline 4 days, ~1.5–2 days focused effort).

## 1. Problem statement (PDF §1)
A growing customer-experience/operations company runs support & operational processes for multiple D2C brands. ≥30 employees across brands, processes and operational pods. ~80% of brands are single-resource (one dedicated employee handles all processes for that brand); the rest have 2–3 employees (different processes, sometimes shared processes). Processes include CS, ACC, Retention, NDR and others. Some processes run 365 days (incl. Sundays & public holidays), some exclude public holidays, some exclude Sundays + holidays. Monthly rostering must respect weekly offs, holidays, planned leaves, comp-offs, availability, process rules and cross-brand allocation. A single weekly off can leave a brand uncovered.

## 2. What to build (PDF §2)
Browser-based tool to: maintain employees/brands/processes/pods/leads/allocations; define working-day rules + minimum coverage; configure availability, weekly offs, leaves, comp-offs, holidays; generate monthly rosters; view at company/pod/brand/process/employee level; detect conflicts before publishing; edit manually with impact validation; handle post-generation changes without full manual rebuild. Support ≥30 employees, extensible.

## 3. Core requirements (PDF §3)
| ID | Requirement | Priority |
|---|---|---|
| R1 | ≥30 employees; multiple brands, pods, processes; pod leads; employees on multiple brands/processes | P0 |
| R2 | Sample data: ~80% single-resource brands; rest 2–3 employees; separate + shared process assignments; some processes need >1 person/day | P0 |
| R3 | Configurable operating rules: 365-day, daily-except-holidays, Sundays+holidays off, per-process differences within a brand, day-specific minimum staffing, per-employee weekly-off patterns | P0 |
| R4 | Distinguish brand operating calendar from employee working schedule | P0 |
| R5 | Monthly roster generation considering calendars, assignments, availability, weekly offs, holidays, leaves, comp-offs, minimum coverage, multi-brand/process employees, preferences | P0 |
| R6 | If constraints cannot all be satisfied: identify + explain conflict, never silently emit invalid roster | P0 |
| R7 | Conflict detection: uncovered required process, overlapping/incompatible assignments, weekly-off/leave vs coverage, insufficient staffing, cross-brand ripple, rule/preference violations; mandatory vs preference distinction | P0 |
| R8 | Five roster views: company, pod, brand, process, employee | P0 |
| R9 | Manual editing with validation of impact | P0 |
| R10 | Post-generation change handling (e.g. sole brand employee unavailable → flag gap + propose resolution; 1-of-3 unavailable → re-evaluate remaining coverage) | P0 |

## 4. Optional features (PDF §6)
Fair weekly-off distribution; preference-based scheduling; auto-regeneration after leave/availability change; backup recommendations; alternative-plan comparison; approval workflows; change notifications; CSV/Excel/Sheets export; AI conflict explanations; dynamic brand/pod/process creation. → Implemented: all except Sheets export & notifications (documented as future work). AI explanations are deterministic-template based (no external API required).

## 5. Submission (PDF §7–§9)
Public URL; GitHub repo + README + `.env.example`; approach note; LinkedIn link (user to add); README answers 8 questions (§8); email to ozair.shaikh@datastraw.in / aryan.jaiswal@datastraw.in CC talent@datastraw with URL, credentials, repo, LinkedIn, 2–3 sentence approach.

## 6. Evaluation lens (PDF §10)
Reliable scheduling logic + clear conflict detection > pretty UI with invalid rosters. Must be able to explain modelling, generation, validation, trade-offs.

## 7. Traceability
Every R1–R10 maps to: DB entities (DATA_MODEL.md), scheduler constraints (SCHEDULING_LOGIC.md), API endpoints (ARCHITECTURE.md), tests (TEST_PLAN.md), acceptance checklist (IMPLEMENTATION_PLAN.md).

## 8. Risks & dependencies
- OR-Tools CP-SAT model size: 36 employees × ~30 days × eligible combos — keep variables sparse (only eligible triples) to stay fast.
- Single-resource brands are inherently fragile: any leave/off on an operating day = infeasible unless a backup assignment exists. Seed includes explicit backup pool + one deliberately understaffed brand to demonstrate diagnostics.
- Deployment needs user credentials — obtained and used on 2026-12-20; the app is live at https://datastraw-smart-roster-web.vercel.app (README §12). Local run is fully verified as well.
