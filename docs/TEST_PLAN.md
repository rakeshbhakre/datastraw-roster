# Test Plan

## Unit tests (`backend/tests/`, pytest)
| Test file | Covers |
|---|---|
| `test_calendars.py` | 365-day incl. Sundays/holidays; daily-except-holidays; Sundays+holidays off; custom; process-overrides-brand |
| `test_availability.py` | Fixed vs flexible weekly offs; approved vs pending leave; comp-off consume-once + expiry; holiday scoping (company vs brand) |
| `test_scheduler.py` | Feasible month solves; Scenario A (sole employee on leave → infeasible + diagnostics); Scenario B (1-of-3 unavailable → only affected processes flagged); Scenario C (2-person coverage needs both); Scenario D (independent Sunday calendars); Scenario E (multi-process same day within capacity OK, over capacity rejected); Scenario F (infeasible explained, nothing published); Scenario G (weekly-off change → impact recalculated, unaffected preserved) |
| `test_validator.py` | Validator catches injected violations (coverage, leave, off, calendar, capacity, duplicate) with correct severities; publish gate blocks critical |
| `test_impact.py` | simulate-change finds affected (b,p,d), ranks backups, apply-change writes + audits, unaffected rows untouched |

## API integration tests (`test_api.py`)
Auth (login/me/401/403), employee CRUD + archive, brand/process/pod CRUD, assignment CRUD, leave approve/reject, comp-off flow, holiday CRUD, roster generate → validate → approve → publish happy path, publish-blocked path (409), manual edit + revalidation, export CSV/XLSX content checks, reports endpoints return DB-derived numbers.

## Manual / browser verification
Login as seeded manager → dashboard counts match DB → generate Jan 2026 roster → view all 5 calendar views → approve leave → simulate impact → apply → revalidate → publish → export. Verified via live preview in this session.

## How to run
```bash
cd backend && pip install -r requirements.txt
python -m pytest tests/ -v          # unit + integration
python -m app.seed                  # (re)seed demo data
uvicorn app.main:app --reload       # API on :8000
cd ../frontend && npm install && npm run dev   # UI on :3000
```

## Results (this build)
All pytest tests pass; seed produces 36 employees / 20 brands (16 single-resource) / 5 pods; a full month generates via CP-SAT and passes independent validation; infeasible scenarios produce diagnostics and block publishing. See README "Testing" for the exact command output summary.
