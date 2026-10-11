# SMARTBIZ 360 — Viva Questions

Answers describe the actual implementation; do not claim Random Forest, real-company results or perfect prediction.

## 1. Why this project?

To connect departmental information into one traceable management investigation and reporting workflow.

## 2. Why business intelligence?

BI converts related operational records into comparable KPIs, trends and drill-down evidence.

## 3. Why predictive analytics?

It estimates potential future outcomes so managers can investigate earlier; estimates remain uncertain.

## 4. Why RFM?

Recency, frequency and monetary value summarize purchasing behavior using observable transactions.

## 5. What is CLV here?

Observed cumulative gross contribution through the reference date, not a forecast of lifetime profit.

## 6. What is CAC?

Marketing spend divided by attributed first-time customers in scope; attribution limitations are disclosed.

## 7. What is ROI here?

Marketing contribution ROI equals attributed revenue minus attributed COGS and spend, divided by spend, times 100.

## 8. What is ROAS?

Attributed revenue divided by advertising spend, expressed as a multiple; it does not deduct product costs.

## 9. What is EOQ?

Economic order quantity balances ordering and holding cost, commonly sqrt(2DS/H); it is a concept, not a claim that this app implements a full EOQ optimizer.

## 10. What is safety stock?

A buffer against demand or replenishment variability; the inventory scenario exposes policy assumptions and service-risk estimates.

## 11. What is attrition?

Employees leaving during a period; the displayed rate divides departures by average opening/closing headcount.

## 12. Why Random Forest?

Random Forest can capture nonlinear interactions, but this project uses regularized logistic regression for churn and attrition. Forests are a future benchmark, not the current algorithm.

## 13. Why K-Means?

It provides reproducible distance-based customer clusters after scaling meaningful RFM features.

## 14. How does forecasting work?

Ridge regression fits trend and annual sine/cosine terms; the last six complete months evaluate errors before refitting.

## 15. What is SWOT?

A structured record of strengths, weaknesses, opportunities and threats.

## 16. What is the BCG Matrix?

A strategic portfolio view using growth and relative share; local share proxies are not independently verified market share.

## 17. What is a Balanced Scorecard?

Objectives and indicators across Financial, Customer, Internal and Learning perspectives.

## 18. Why PostgreSQL?

Relational integrity, transactions, expressive queries and reliable multi-user persistence suit linked enterprise facts.

## 19. Why FastAPI?

Typed request validation, dependency-based security and generated API documentation fit the service architecture.

## 20. Why React?

Reusable components and state-driven rendering support interactive analytical workspaces.

## 21. What are the main limitations?

Synthetic data, limited outcome labels, simplified accounting, approximate uncertainty and incomplete external deployment validation.

## 22. What is gross profit?

Revenue minus the historical cost of sold products.

## 23. What is net profit?

Gross profit minus recognized operating expenses in this simplified management model.

## 24. What is AOV?

Revenue divided by distinct orders in the same scope.

## 25. How is inventory turnover calculated?

Period COGS divided by average opening and closing inventory value; it is not annualized.

## 26. How is supplier score calculated?

60% on-time delivery, 25% accepted-unit quality and 15% a bounded lead-time score.

## 27. How do you ensure consistency?

Foreign keys, deterministic generation, linked source facts and reconciliation tests.

## 28. Why deterministic seeding?

A fixed seed allows another evaluator to regenerate the same business records and investigate discrepancies.

## 29. How much history exists?

Thirty months, January 2024 through June 2026.

## 30. How is leakage avoided?

Features use only information available at the snapshot; outcome and validation periods are separated in time.

## 31. What is precision?

True positives divided by predicted positives; undefined precision is not reported as a fabricated success.

## 32. What is recall?

True positives divided by actual positives; low attrition recall is disclosed.

## 33. What is F1?

The harmonic mean of precision and recall when meaningful.

## 34. What is ROC-AUC?

A threshold-independent ranking measure for binary risk when both outcome classes are available.

## 35. What are MAE and RMSE?

MAE measures average absolute error; RMSE penalizes large errors more strongly.

## 36. What does R² mean?

Explained variance relative to a mean baseline; negative values indicate worse performance than that baseline.

## 37. How are clusters evaluated?

Silhouette measures separation/cohesion; unsupervised clusters do not have classification accuracy.

## 38. Does the copilot require an API key?

No. Supported intents use deterministic analytics with database evidence. External enhancement is optional.

## 39. Does the copilot know everything?

No. It reports available context, period and limitations and does not invent missing facts.

## 40. Are scenario outputs guaranteed?

No. They are conditional estimates based on historical relationships and explicit assumptions.

## 41. How are passwords stored?

As Argon2 hashes, not plaintext; local seed credentials are kept outside source control.

## 42. How does JWT revocation work?

Tokens carry a session version checked against PostgreSQL. Logout and security changes increment that version.

## 43. Why enforce permissions in the backend?

A user can bypass hidden buttons and call APIs directly, so every protected operation must authorize independently.

## 44. What is audited?

Authentication, business mutations, scenario runs, reports and administrative actions with actor, time, entity and result.

## 45. What happens if audit persistence fails?

Transactional business changes roll back; failed-request/download logging is best effort if the database is unavailable.

## 46. What are report formats?

PDF for presentation, XLSX for structured sheets and CSV for normalized tabular export.

## 47. How is profitability reconciled?

Order-line revenue and cost are compared with sales facts, recognized expenses and report aggregates.

## 48. Is marketing attribution causal?

No. An attributed order is associated with a campaign; incremental lift requires an experiment or stronger causal design.

## 49. What is the business health score?

A disclosed heuristic combining six domains; it is not a learned probability or audited industry benchmark.

## 50. What is the practical contribution?

A working integrated workflow from KPI signal to data, prediction, scenario, grounded answer and management report.
