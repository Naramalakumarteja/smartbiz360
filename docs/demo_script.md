# SMARTBIZ 360 — 12-minute final-year demonstration

## Preparation (before the audience arrives)

Use synthetic data only. Check `data/demo-readiness.json`, sign in once, and keep the historical period visible. Use an administrator or executive account for cross-business views. Credentials are listed by email in README; use the private `.env` SEED_PASSWORD, unless that account was subsequently reset. Do not display `.env`, tokens or passwords on the projector.

Current workspace commands, in PowerShell:

```powershell
Set-Location 'C:\Users\tejak\Documents\Codex\2026-10-08\files-pasted-by-the-user-you-2\outputs\smartbiz360'
$py = 'C:\Users\tejak\Documents\Codex\2026-10-08\files-pasted-by-the-user-you-2\work\venv\Scripts\python.exe'
& .\scripts\start-postgres.ps1
& $py -m scripts.prepare_demo
& $py -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Run the frontend in a second terminal from the same project root:

```powershell
Set-Location 'C:\Users\tejak\Documents\Codex\2026-10-08\files-pasted-by-the-user-you-2\outputs\smartbiz360\frontend'
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

If these ports already respond, reuse the running services rather than start duplicates. Validate from the project root with:

```powershell
& $py -m scripts.demo_check --output data/demo-readiness.json
```

Native UI: http://127.0.0.1:5173. Docker is a separate deployment and database. After installing/starting Docker Desktop, use `docker compose build` and `docker compose up -d` from the project root; set `$env:DEMO_PORT='5174'` if the native frontend remains running.

## Business story

**Question:** Where should management focus to protect profitability while growing sales? Select a real condition displayed by the seeded data. Do not claim that profit declined unless the chosen period actually shows that decline. This story connects an observed issue with investigation and conditional action, not a guaranteed improvement.

| Time | Screen and action | Talking point / expected evidence |
|---|---|---|
| 0:00–0:45 | Login as admin@nexora.demo | Synthetic enterprise, 30 months of history, role-protected workspaces. Keep password masked. |
| 0:45–2:00 | Executive Dashboard; default Apr–Jun 2026 | Read revenue, profit and margin alongside previous-period changes. Open health definitions. Explain that the score is a disclosed heuristic. |
| 2:00–2:45 | Alert center / performance spotlight | Choose an actually displayed supplier, stock, margin or marketing alert. State its date and source. If no desired alert appears, select a low-margin product from the rankings. |
| 2:45–4:15 | Sales, then Finance or Supply Chain | Filter to the same dates and relevant category/branch. Inspect order/product/supplier tables. Distinguish revenue growth from contribution and operating expenses. |
| 4:15–5:15 | Customers | Show RFM segments and observed CLV. Open a customer profile/table row. Explain that historical value differs from future lifetime profit. |
| 5:15–6:45 | Predictive Analytics | Show revenue forecast with horizon selector, interval and holdout metrics. Inspect churn or demand risk. Read the actual model algorithm and limitations; do not call logistic regression Random Forest. |
| 6:45–8:15 | Scenario Simulator | Select Price Change and the investigated product/category. Compare a neutral baseline with +5% price, displaying the elasticity assumption. Read demand, revenue and gross-profit differences. Save as “Demo — margin investigation”. Do not describe the estimate as causal proof. |
| 8:15–9:30 | Nexora Business Copilot | Ask “What should management investigate this month?” or “Which supplier is performing poorly?” Show period, key metrics, contributing factors, recommended investigation and supporting data. Keep optional LLM mode off. |
| 9:30–11:00 | Reports | Generate Executive Monthly Report for June 1–30, 2026. Preview it, download PDF, then show workbook worksheets and CSV availability. Show persistent history. |
| 11:00–12:00 | Administration and conclusion | Show roles, current user status and the new scenario/report audit events. Explain backend authorization and session revocation. Conclude with the evidence → prediction → scenario → report workflow and its limitations. |

For a 15-minute slot, add HR/team indicators and Strategy objectives, then show Knowledge and Compliance briefly. Avoid creating or resetting accounts during the presentation; those flows are covered by isolated security tests.

## Failure recovery

- A 401 means the session expired or was revoked: sign in again. Do not weaken authentication.
- If API health is unavailable, check PostgreSQL and backend logs; do not reseed or reset data to mask the problem.
- An empty view may reflect filters: restore the recorded historical range rather than changing facts.
- If models are unavailable, run the documented training command before the demonstration; do not invent forecasts.
- If the API or UI cannot run, use clearly labeled earlier screenshots and saved report artifacts, explicitly stating that they are recorded evidence rather than a live demo.
- At completion, preserve saved scenarios/reports or use the report's recoverable trash. Do not reset the database.

## UI acceptance checklist (manual / pending browser access)

At desktop and narrow/mobile widths, check navigation, sidebar dismissal, tables' horizontal scrolling, chart labels, date/dimension filters, forms, loading/error/empty states and report/scenario actions. Switch light/dark mode and reload to verify theme persistence. Check keyboard focus, Escape/close behavior and focus return in dialogs. Inspect browser console/network for errors. Sign in as a manager and confirm the Admin hash route does not render protected content. These checks must be marked passed only after observation; HTTP success alone is insufficient.
