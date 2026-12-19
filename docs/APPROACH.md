# Approach note — DATASTRAW Smart Roster

*Short architecture/approach summary for submission.*

## What was built

A complete Smart Roster Management System: FastAPI + SQLAlchemy backend, Next.js
(TypeScript) frontend, and a two-module scheduling core — an **OR-Tools CP-SAT
generator** and an **independent validator** — with a gated publish workflow,
five roster views, manual editing with revalidation, change-impact simulation
with validated backup recommendations, conflict centre, reports and exports.
36 seeded employees, 20 brands (80% single-resource), 6 processes, 5 pods,
deterministic seed data.

## Core engineering decisions

1. **Solver, not heuristics, not LLM.** Monthly rosters are a binary
   constraint-satisfaction problem: `x[employee, brand, process, date]`. Hard
   constraints (coverage, calendars, leave, fixed offs, eligibility, workload
   caps, locks) are CP-SAT constraints; preferences (preferred offs, workload
   balance, fairness, churn) form a weighted objective. Variables are created
   only for *eligible* tuples, which keeps a 31-day month at ~3.7k variables and
   solve times around a second for typical instances.

2. **One rule engine, three consumers.** `domain.Rules` preloads calendars,
   coverage, leaves, offs, availability and assignments once and answers every
   rule query in memory. The scheduler, the validator and the impact simulator
   all consume the same implementation — so they cannot disagree — while the
   validator still re-derives results from raw DB state rather than trusting
   solver output. This also makes validation O(rows), not O(rows × queries)
   (~0.2 s for 1,300 rows).

3. **Honest solver outcomes.** `optimal`, `feasible`, `infeasible` and
   `unknown` are distinct, surfaced verbatim in the UI. Infeasibility returns
   per-slot diagnostics (date, brand, process, required vs eligible, block-reason
   histogram, suggested action). A required slot with zero eligible variables is
   reported as infeasible — never silently skipped.

4. **Publish gate = independent validation.** Publishing re-runs the validator
   and refuses (HTTP 409) while any critical issue exists. Validation findings
   are persisted as conflicts (replacing prior findings, so stale issues cannot
   linger) and drive the Conflict Centre. The validator checks coverage, leave,
   weekly offs, availability, calendars, eligibility, capacity, duplicates and
   weekly workload straight from the database.

5. **Change management before regeneration.** `simulate-change` computes
   affected rows, guarantees unaffected rows are preserved, recalculates
   coverage per affected date, and ranks backup candidates by real checks
   (eligibility, availability, workload, overlap). `apply-change` validates
   before committing and writes audit records. Partial fixes are manual cell
   edits with immediate revalidation; full regeneration preserves locked rows.

6. **Configurable business rules, documented assumptions.** Calendar rules,
   coverage minima (default/dow/date), workload caps, weekly-off type,
   holidays (company vs brand) and solver weights are all data/config — see
   `ASSUMPTIONS.md` for every assumption taken where the PDF was silent.

7. **No fake functionality.** Every dashboard number, chart, filter and roster
   cell is served by the API from the database; RBAC is enforced server-side
   (verified: employee role receives 403 on all write endpoints); exports are
   generated from live data.

## Testing strategy

30 pytest tests: calendar/availability unit tests, assessment edge-case
scenarios A–G (sole-resource on leave → infeasible + explained; partial
unavailability flags only affected processes; two-person coverage; independent
Sunday calendars; same-day multi-process capacity; insufficient staffing
explained; change impact preserves unaffected work), validator catches injected
violations, publish gate blocks, and API integration covering auth, RBAC, CRUD
and the full generate → validate → approve → publish → export lifecycle.

## Deliberate omissions

- No LLM anywhere (assessment: CP-SAT is the generator; explanations are
  deterministic rule-based text).
- No microservices: one modular FastAPI app + one Next.js app.
- AI-assisted natural-language queries listed as future work, not fake work.
