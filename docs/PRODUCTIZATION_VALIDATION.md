# Productization validation — 2026-10-11

## Scope and actual results

Existing working systems and demo credentials were preserved. No application database reset was performed. A stale PostgreSQL PID file was archived only after verifying no PostgreSQL process/listener existed; the reused PID belonged to an unrelated process, which was left untouched.

| Check | Result |
|---|---|
| Native PostgreSQL/API/frontend | Started; API live checks passed; frontend / and proxied /api/health returned HTTP 200 |
| Live readiness script | 33 checks passed; eight demo logins and core module APIs |
| Productization regression | 4 passed against isolated PostgreSQL smartbiz_test |
| Earlier full security/business/ML/reporting regression | 172 passed; prior verified baseline, not rerun in this polish pass |
| Frontend | TypeScript/Vite build passed; 2 Vitest tests passed |
| Demo preparation | Migration/seed validation passed; existing model artifacts verified |
| Saved-model evaluation | All six model evaluations recomputed |
| Route source inspection | All 18 authenticated navigation entries present, plus login |
| Documentation | README, 20-section project report, 50 viva answers, 12-minute demo script |
| Docker build/up | Blocked: docker executable unavailable; configuration changed but not container-verified |
| Current browser visual/console/mobile checks | Blocked by saved browser site-access permission |

## Live business totals

These totals cover all recorded history (January 2024–June 2026), not the executive default quarter. Monetary values are INR. Registered customers number 1,200; purchasing customers below count only those with orders.

- revenue: 648,868,007.63
- gross_profit: 239,434,484.48
- expenses: 195,067,572.01
- net_profit: 44,366,912.47
- profit_margin: 6.84
- orders: 12,000
- customers: 1,179

## Forecast evaluation

- revenue: {"MAE": 3309067.892711, "RMSE": 3922090.390962, "R2": -3.333357, "seasonal_naive_MAE": 3605107.758333}
- demand: {"MAE": 5.371966, "RMSE": 6.90643, "R2": 0.604748, "seasonal_naive_MAE": 5.534722}
- churn: {"accuracy": 0.565843, "precision": 0.477778, "recall": 0.320896, "F1": 0.383929, "ROC_AUC": 0.609147, "Brier": 0.225561, "majority_accuracy": 0.578427, "positive_labels": 938, "negative_labels": 1287}
- attrition: {"accuracy": 0.96875, "precision": null, "recall": 0.0, "F1": 0.0, "ROC_AUC": 0.951284, "Brier": 0.028495, "majority_accuracy": 0.96875, "positive_labels": 7, "negative_labels": 217}
- segmentation: {"silhouette": 0.415598}
- marketing: {"MAE": 7.563283, "RMSE": 9.558589, "R2": 0.725579, "mean_baseline_MAE": 15.125}

## What was validated

Financial checks independently reconstruct revenue, COGS, gross/net profit, margin and AOV from order lines and expenses. Marketing checks reconcile campaign contribution ROI/ROAS and acquisition cost. Customer checks reconcile observed CLV. Workforce and movement facts independently verify period attrition and inventory turnover. Supplier weights reconcile with delivery/quality/lead-time values. A database-failure test verifies HTTP 503 without internal details. Live checks validate all demo roles, admin denial, empty periods, invalid scenario input and database quality. Saved model metrics are recalculated from validation ledgers; limitations are retained.

## Evidence files

- `data/demo-readiness.json`: live API checks and business totals (no passwords/tokens).
- `data/demo-model-evaluation.json`: recomputed metrics and methodology notes.
- `tests/test_productization.py`: independent metric and database-failure checks.
- `docs/SECURITY_ADMIN.md`: previous full-suite evidence.

## Remaining acceptance work

1. Enable browsing for http://127.0.0.1:5173 in the app site permissions, then verify desktop/mobile layouts, charts, dialogs, forms, theme, keyboard operation and console/network errors. No current screenshot or visual pass is claimed.
2. Install/start Docker with Compose v2, then run `docker compose build` and `docker compose up -d`. Verify initializer completion, service health and Nginx `/api` proxy on the published port. The current host has no Docker executable, so image build/start and Nginx syntax/runtime remain unverified.
3. Retain non-failing warnings in the record: Vite bundle exceeds 500 KB, Starlette/httpx deprecation, and a NumPy timedelta warning in the independent test calculation. These were not hidden or used to claim failure-free production readiness.

## Commands used

```text
python work/test_postgres.py tests/test_productization.py
python -m scripts.prepare_demo
python -m scripts.demo_check --output data/demo-readiness.json
python -m ml.pipeline evaluate --output data/demo-model-evaluation.json
npm run build
npm test
docker compose build  # failed: command unavailable
docker compose up -d  # failed: command unavailable
```

Python commands used the existing workspace work/venv runtime. Exact launch commands are in demo_script.md. Container and browser blockers prevent calling this a fully acceptance-tested deployment.
