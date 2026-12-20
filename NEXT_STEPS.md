# Next steps — read me

Last updated: 2026-12-21. This file tells you exactly what remains to do.

## Already done (no action needed)

- **Live app:** https://datastraw-smart-roster-web.vercel.app
- **Live API:** https://datastraw-smart-roster-api.vercel.app
- Database (Supabase) seeded: 36 employees · 5 pods · 20 brands · 6 processes ·
  holidays · leaves · comp-offs · 4 demo accounts
- Live verification through the public URL: login → CP-SAT generate
  (`feasible`, 3,742 variables) → validation (0 criticals, publishable) →
  approve → publish → CSV + XLSX exports; every edit path on a published
  roster returns 409
- Tests: pytest 30/30 including the publish-gate assertions
- README §12 documents the real deployment topology and the verification log

## What you need to do now

### Step 1 — Sync the updated files to your PC

Your GitHub repo is missing the latest changes (the most recent commit only
contained two accidental package files, because your local folder predates the
deployment work).

1. Download `datastraw-roster-updated.zip` from the Arena workspace.
2. Right-click the zip → **Extract All…** → browse to
   `C:\Users\Asus\OneDrive\Documents` → click **Extract**.
3. When Windows asks, choose **Replace the files in the destination**.
   Your `.git` folder stays untouched — the zip does not contain it.

### Step 2 — Delete two junk files

In `C:\Users\Asus\OneDrive\Documents\datastraw-roster` (File Explorer,
next to README.md) delete:

- `package.json`
- `package-lock.json`

### Step 3 — Commit and push (PowerShell, one line at a time)

```powershell
cd C:\Users\Asus\OneDrive\Documents\datastraw-roster
```

```powershell
git add -A
git commit -m "Sync deployment: README section 12, published-roster guard, tests, Dockerfile"
git push
```

### Step 4 — Verify on GitHub

Open https://github.com/rakeshbhakre/datastraw-roster and confirm:

- The README begins with **"DEPLOYED and live-verified on 2026-12-20"**
- `backend/Dockerfile`, `backend/.python-version`, `backend/.vercelignore` exist
- The two package files are gone

## Submission package

- **App URL:** https://datastraw-smart-roster-web.vercel.app
- **Repository:** https://github.com/rakeshbhakre/datastraw-roster
- **Approach note:** `docs/APPROACH.md`
- **Deployment log:** README §12

| Role | Login |
|---|---|
| admin | admin@datastraw.test / Admin123! |
| manager | manager@datastraw.test / Manager123! |
| pod lead | lead@datastraw.test / Lead123! |
| employee | employee@datastraw.test / Employee123! |
