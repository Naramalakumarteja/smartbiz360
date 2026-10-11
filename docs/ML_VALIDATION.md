# Executed ML validation

Verified on 2026-10-09 against native PostgreSQL.

- Full suite: 80 backend tests passed on the isolated smartbiz_test database.
- After the final artifact/export and datetime compatibility adjustments: all 15 predictive tests passed again on PostgreSQL; only the existing TestClient dependency deprecation warning remains.
- Frontend: 2 tests passed, TypeScript/Vite production build passed. Non-blocking bundle-size warning: approximately 732 KB before compression.
- All six model tabs rendered charts, tables, performance and model notes in the browser. Horizon selection changed forecast/stock coverage. Campaign inference using an observed first-week example returned 21.2 remaining conversions; a CSV download completed.
- Training, evaluation, checksum-verified loading and prediction-generation scripts all ran successfully against the project database.
- Tests cover deterministic retraining, reloaded inference equivalence, future-data feature isolation, mature temporal labels, metric recomputation, checksum rejection, horizon bounds, stock-out calculations, exports, input validation and authorization.

Current model version: `b66488b7236b22ee`. Data through `2026-06-30`.

| Model | Evaluation | Result |
|---|---|---|
| revenue | 24 train / 6 holdout | MAE 3,309,067.89; RMSE 3,922,090.39; R² -3.333 |
| churn | 4481 train / 2225 holdout | Accuracy 0.566; majority 0.578; recall 0.321; ROC-AUC 0.609; positives 938 |
| attrition | 551 train / 224 holdout | Accuracy 0.969; majority 0.969; recall 0.000; ROC-AUC 0.951; positives 7 |
| demand | 2880 train / 720 holdout | MAE 5.37; RMSE 6.91; R² 0.605 |
| segmentation | 1179 train / 0 holdout | Silhouette 0.416; unsupervised, no holdout accuracy |
| marketing | 96 train / 24 holdout | MAE 7.56; RMSE 9.56; R² 0.726 |

Revenue errors are INR; demand errors are units per product-month; marketing errors are remaining conversions per campaign. These are historical synthetic-data results, not promised future accuracy.

The model cards deliberately disclose poor/uncertain results: revenue negative R², churn below majority accuracy, and zero attrition recall with only seven positive validation examples. No promotion data or artificial high-risk scores were invented.

Browser checks were interactive rather than an automated end-to-end suite. Docker Compose startup was updated but was not executed here.