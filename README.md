# SMARTBIZ 360 — Nexora Business Intelligence

An MBA/final-year demonstration platform for **Nexora Retail & E-Commerce Pvt. Ltd.** It connects enterprise analytics, predictive models, transparent scenario estimates and a database-grounded business copilot. All company records are synthetic; monetary values are INR. It is a decision-support and compliance-tracking tool, not an autonomous manager or legal adviser.

## Features

- Executive command center: ten KPIs, six-domain health score, alerts, comparisons and forecast.
- Twelve business modules: Sales, Customers, Finance, HR, Marketing, Digital Marketing, Operations, Supply Chain, Strategy, Leadership, Knowledge and Compliance.
- Six reproducible ML pipelines: revenue, demand, churn, attrition, customer clustering and marketing performance.
- Six scenario types with historical baselines, explicit assumptions, saved comparisons and exports.
- Nexora Business Copilot: deterministic answers without an API key; optional external enhancement requires explicit opt-in.
- Nine reports, immutable report snapshots, PDF/XLSX/CSV downloads and recoverable history.
- Administration: role permissions, user lifecycle, JWT revocation and transactional audit events.
- Login-failure throttling: eight failures per 15-minute window per client/email key, backed by Render Key Value in the hosted deployment.
- Appearance settings: nine built-in palettes with account-scoped browser preferences.
- Databricks integration foundation: per-login OAuth service-principal connection, encrypted credentials, connection test, capped table list and 50-row read-only previews. Existing business modules continue using synthetic demo data until source-to-module mappings are implemented.

## Architecture and technology

React 19 + TypeScript + Vite + Recharts → same-origin `/api` proxy → FastAPI → SQLAlchemy → PostgreSQL 16. Pandas/NumPy implement analytics; scikit-learn and joblib implement ML; Alembic manages schema; ReportLab/openpyxl implement exports. Docker serves the compiled frontend through unprivileged Nginx, with internal backend/database services and persistent database/model volumes.

## Folder structure

```text
backend/app/     API, authentication, ORM models, administration, audit
analytics/       business metrics, executive read model, scenarios, copilot
ml/              feature engineering, training, evaluation, saved inference
database/        migrations, deterministic generator, seed/reset/quality
frontend/src/    React workspaces, components, CSS and display tests
reporting/       report snapshots and PDF/XLSX/CSV exporters
scripts/         environment initialization, demo preparation, live checks
tests/          isolated API, data, ML, reporting and security regression tests
docs/           project report, viva answers, demo script, methodology
data/           private runtimedata/artifacts (not source-controlled)
```

## Installation and environment

Prerequisites: Python 3.12, Node.js 22/npm, PostgreSQL 16; Docker Desktop with Compose v2 is optional. Run commands from the project root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe scripts/init_env.py
cd frontend
npm ci
cd ..
```

`init_env.py` generates random credentials only when `.env` is absent. It never replaces an existing environment. Configure `DATABASE_URL` for your PostgreSQL instance, `POSTGRES_PASSWORD`, a random `JWT_SECRET` (at least 32 characters), `SEED_PASSWORD`, and explicit `CORS_ORIGINS`. See `.env.example` for variable names, not usable credentials. Generated passwords use URL-safe characters; percent-encode other passwords when placing them in database URLs. Keep `.env` private. Optional `OPENAI_API_KEY` and `COPILOT_LLM_MODEL` are unnecessary for deterministic Copilot mode.

## Database and demo data

Create database `smartbiz` and its `smartbiz` owner in PostgreSQL; match the password and host/port in `.env`. The existing native installation uses port **55432**, while a new default environment uses **5432**. Docker supplies its own isolated database and overrides `DATABASE_URL` internally.

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_demo
```

Preparation migrates through the current head, seeds or validates seed 360, and trains models only if no saved model bundle exists. It validates existing bundles rather than silently replacing corrupt files. Seeded history spans January 2024–June 2026, with 12,000 orders, 1,200 customers, 120 products and 120 employee records. Existing business records and user passwords are preserved.

Regeneration commands are documented in `docs/DATA_ENGINEERING.md`. Reset is deliberately separate and requires `--confirm-synthetic-reset`; do not reset a demonstration you want to preserve.

## Run locally

Backend terminal, from the project root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Frontend terminal:

```powershell
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open http://127.0.0.1:5173. Native PostgreSQL users with the bundled cluster can run `scripts/start-postgres.ps1`. Never delete a PID file without checking whether its cluster is running. Use the project virtual environment created in the setup section (or the equivalent interpreter path for your operating system); see `docs/demo_script.md` for the demonstration workflow.

## Docker setup

```powershell
python scripts/init_env.py
docker compose build
docker compose up -d
docker compose ps
docker compose logs initialize backend
```

Open http://127.0.0.1:5173 after initialization finishes. If native Vite already occupies 5173, set `$env:DEMO_PORT="5174"` before Compose startup. Only the frontend is published, on loopback. API requests are reverse-proxied through Nginx. PostgreSQL/model data persist in named volumes. `docker compose down` stops services while retaining volumes; do not use `down -v` unless deliberately discarding the container demonstration.

Initialization is a one-shot migration/seed/model service; the API waits for it, and Nginx waits for API health. Rebuild after source changes. This is a local production-style topology; public hosting additionally needs TLS, secret management, operational monitoring and backups. **Docker execution could not be verified on this machine because the Docker executable is unavailable.**

## Demo accounts — local demonstrations only

| Role | Email |
|---|---|
| Admin | admin@nexora.demo |
| Executive | executive@nexora.demo |
| Finance | finance_manager@nexora.demo |
| HR | hr_manager@nexora.demo |
| Marketing | marketing_manager@nexora.demo |
| Operations | operations_manager@nexora.demo |
| Supply Chain | supply_chain_manager@nexora.demo |
| Analyst | analyst@nexora.demo |

On a fresh seed, these accounts share the randomly generated **SEED_PASSWORD in your private `.env`**, stored as Argon2 hashes in PostgreSQL. No public default password is embedded in the repository. Subsequent password resets take precedence; reseeding does not reset accounts. ADMIN alone manages users/audits; ADMIN, EXECUTIVE and ANALYST can access cross-business summaries. Managers have their assigned modules. Logout revokes all sessions for the account.

## API information

Native API schema: http://127.0.0.1:8000/docs; OpenAPI: `/openapi.json`. Authenticated routes require `Authorization: Bearer <token>`. `/api/health` checks PostgreSQL; `/api/auth/login` issues a 30-minute JWT. Core families: `/api/business/{module}`, `/api/executive`, `/api/predictive`, `/api/scenario-lab`, `/api/copilot`, `/api/reporting`, `/api/admin`. API docs are intentionally not published by the Docker frontend proxy.

## ML pipeline

```powershell
python -m ml.pipeline train --outputdata/model-training.json
python -m ml.pipeline evaluate --outputdata/model-evaluation.json
python -m ml.pipeline load
python -m ml.pipeline predict --outputdata/predictions.json
```

Revenue and demand use scaled Ridge trend/annual harmonics; churn and attrition use regularized logistic regression; customer segmentation uses log-RFM K-Means; marketing uses Ridge regression. Classification is temporally validated; forecasts hold out six complete months. Store and load models only from trusted local artifacts. See `docs/PREDICTIVE_ANALYTICS.md` and `docs/METRICS.md` for definitions and caveats.

## Tests and demo readiness

```powershell
python -m pytest tests -q
python -m scripts.demo_check --outputdata/demo-readiness.json
cd frontend
npm test
npm run build
```

Backend tests default to disposable SQLite. To test PostgreSQL, set `SMARTBIZ_TEST_DATABASE_URL` to a separate database named exactly `smartbiz_test`; tests intentionally clear that database. Never use the application database. For constrained environments, pass pytest `--basetemp` pointing to a new writable test directory. The live checker logs in all eight demo roles, checks important routes, permissions, invalid input, empty results and data quality; it creates audit events but no business mutations. Browser rendering is a separate acceptance check.

## Screenshots

The following are representative demonstration captures from the synthetic-data environment. They illustrate the product UI and workflows; they are not live customer data or proof of current deployment state.

<p align="center">
  <img src="docs/dashboard.png" alt="SMARTBIZ 360 executive dashboard" width="48%">
  <img src="docs/executive-mobile.png" alt="SMARTBIZ 360 mobile executive dashboard" width="48%">
</p>
<p align="center">
  <img src="docs/business-modules.png" alt="SMARTBIZ 360 Knowledge workspace" width="48%">
  <img src="docs/predictive-dashboard.png" alt="SMARTBIZ 360 predictive analytics" width="48%">
</p>
<p align="center">
  <img src="docs/copilot-answer.png" alt="SMARTBIZ 360 Business Copilot" width="48%">
  <img src="docs/reporting-preview.png" alt="SMARTBIZ 360 reporting preview" width="48%">
</p>

These are recorded captures. Check the live demo for the current interface.

## Project documentation

- `docs/project_documentation.md`: MBA report.
- `docs/viva_questions.md`: viva preparation.
- `docs/demo_script.md`: 10–15 minute demonstration and startup commands.
- `docs/PRODUCTIZATION_VALIDATION.md`: actual verification and outstanding blockers.
- `docs/SECURITY_ADMIN.md`: authorization and audit behavior.

## Limitations and future enhancements

Synthetic data cannot establish real-world predictive validity. Observed CLV is historical gross contribution, not discounted future lifetime value. Attrition predictions have limited positive outcomes and require human interpretation. Health/supplier scores are disclosed heuristics. Scenario estimates are conditional assumptions, not causal guarantees. Historical compliance alerts are tracking aids, not legal opinions. Fiscal accounting omits several real-world tax/returns/financing treatments. Future work: real ingestion/connectors, richer accounting, model calibration/drift monitoring, automated browser/accessibility regression, document versioning, notification delivery and production operations.
