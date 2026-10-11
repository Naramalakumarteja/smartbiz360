# Predictive analytics

The Predictive Analytics sidebar opens `#/forecasting`. All six pipelines train on the configured project database, currently PostgreSQL. Source facts and parameters are fingerprinted; no forecast values or probabilities are hard-coded. The snapshot ends 2026-06-30, the last complete sales month. Models do not pretend to have October 2026 observations.

## Run the pipeline

From the project root with the configured Python environment:

```powershell
python -m alembic -c backend/alembic.ini upgrade head
python scripts/train_models.py --output docs/model-training.json
python scripts/evaluate_models.py --output docs/model-evaluation.json
python scripts/load_models.py
python scripts/generate_predictions.py --output data/model-predictions.json
```

Equivalent commands are `python -m ml.pipeline train`, `evaluate`, `load` and `predict`. Training saves models automatically; no separate manual serialization step is required. Startup scripts train after seeding. Manual API startup requires running training once. Retrain after changing source data; browser Refresh reloads the saved snapshot rather than retraining.

Model artifacts live in data/models and are excluded from source control. The current manifest and SHA-256 checksum protect against accidental corruption. They do not make untrusted pickle files safe: artifacts must remain trusted local files. Model metadata and prediction snapshots are stored in PostgreSQL ml_models by name/version. A six-model run is published in one database transaction; previous versions remain available through `/api/predictive/models`.

The version incorporates a fingerprint of ordered database facts, pipeline source and core library versions. Seed 360 fixes randomized algorithms. Reproducibility is tested by training twice and comparing forecasts, probabilities, assignments and versions. Training timestamps intentionally change. The delivered dependency environment is recorded in ml-environment.json; reproduce within those library versions. Joblib loading validates its scikit-learn version and file checksum.

## Models and definitions

| Model | Method | Target and evaluation |
|---|---|---|
| Revenue | Standardized time trend and annual sine/cosine, ridge regression | Monthly recognized sales revenue. Train 24 months, hold out 6, then refit all 30. Compare seasonal-naive MAE. Horizon 1–12 months. |
| Customer churn | Median imputation, scaling and regularized logistic regression | No purchase in next 90 days, among previous purchasers. Quarterly mature snapshots; temporal holdout with a label-maturity gap. RFM, AOV, recent purchasing/trend and tenure. |
| Employee attrition | Numeric imputation/scaling, department one-hot and regularized logistic regression | Recorded exit in next 90 days among active employees at each snapshot. Historical 90-day payroll, overtime, attendance, satisfaction, performance and training plus tenure/department. |
| Product demand | Separate seasonal ridge model per product | Monthly units; last six months held out for each product. Category forecasts sum products. Current stock is compared with cumulative demand for the chosen horizon. |
| Customer segmentation | log1p RFM, standardization, K-Means with four clusters | Current purchasing customers. Cluster names rank fitted centroids by frequency/value relative to recency. Silhouette is a fit-separation diagnostic, not supervised accuracy. |
| Campaign performance | Standardized/one-hot ridge regression | At day 7, estimate remaining campaign conversions from observed first-week spend, impressions, clicks, conversions, planned remaining days and channel. Train campaigns end before the final six start-months held out. |

Classification cutoffs use only facts available at that time, and labels mature for 90 days before entering training. Monthly HR observations are usable only after month-end. Tests alter future sales and HR facts and confirm that earlier feature snapshots do not change. Customer and employee IDs are not model features. Repeated entities can appear across time, so evaluation represents future-period behavior, not generalization to unseen people.

Promotion history is absent and excluded, not fabricated. Payroll reflects paid days rather than a clean history of contractual salary. Department is treated as stable because transfer history is unavailable. These limitations are visible in the model notes.

## Reading outputs honestly

Revenue bands use the 90th percentile of only six absolute holdout errors. They are approximate error scenarios, not a calibrated 90% prediction interval. No uncertainty guarantee is made for long horizons. Forecasts are clipped at zero. Product upper scenarios are summed conservatively; they are not a joint probabilistic interval.

Stock-out labels assume no future replenishment or returns: High when point demand exceeds inventory, Medium when only the upper scenario exceeds inventory, otherwise Low. They are not probabilities of a stock-out.

Churn/attrition risk labels use management thresholds: Low <40%, Medium 40–70%, High ≥70%. Classification accuracy/precision/recall/F1 use a separate 50% decision threshold. ROC-AUC is unavailable for a one-class holdout. Precision is unavailable when the model predicts no positives. Missing metrics display Unavailable rather than invented zero scores. Brier loss and majority-class baseline accuracy help interpret imbalance.

Attrition has few exits. Its high accuracy matches the majority baseline and recall is zero at the evaluation threshold. Scores are exploratory and must not determine individual employment outcomes. Churn does not beat majority accuracy. Revenue has negative holdout R², which the UI prominently discloses. Demand and marketing outperform their shown simple baselines on MAE. Synthetic historical performance is not evidence of real-world predictive validity.

Important classifier factors are positive additive contributions to fitted log-odds; feature importance uses absolute fitted coefficients. The UI reports associations with predicted risk, not causes. Cluster profiles expose centroid recency, frequency and monetary value for interpretable business labels.

The marketing table contains the original out-of-time holdout predictions. The interactive estimator loads the final saved model; its initial input examples are real recorded first-week activity. Editing those values creates a conditional scenario. Those estimates are not validation results or causal effects of spending changes. `generate_predictions.py` re-executes final saved models, with entity IDs and month mapping; `evaluate_models.py` recalculates evaluation from the untouched holdout prediction ledger.

## API and access

- GET `/api/predictive/dashboard?horizon=6`: six model views, horizon-scoped forecasts, risk tables, cluster profiles and metadata.
- GET `/api/predictive/models`: persisted model-version metadata/history.
- GET `/api/predictive/export/{revenue|churn|attrition|demand|segmentation|marketing}?horizon=6`: prediction CSV with version/as-of metadata. UI search filters only the displayed table; export includes all predictions for that model/horizon.
- POST `/api/predictive/marketing/estimate`: validated first-week campaign inference. Rejects invalid funnel ordering and unseen channels.

Existing forecasting permissions apply: ADMIN, EXECUTIVE and ANALYST. Model training remains an operator CLI action. GET requests never train. Missing artifacts/models produce actionable errors. The UI has loading, retry, empty-table and inference error states.

## Validation

See ML_VALIDATION.md and model-evaluation.json. No external training service or data transfer is used. Production monitoring, calibrated uncertainty, more attrition outcomes and broader out-of-time validation remain future improvements.
