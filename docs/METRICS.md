# Current metric definitions

All monetary values are INR. Selected dates are inclusive. Compare metrics only across matching scope and period. Missing/zero denominators are handled by each API's disclosed convention; unavailable executive ratios are null, not fabricated trends.

| Metric | Definition |
|---|---|
| Revenue | Sum of order-item quantity × historical selling price; linked sales reconcile |
| COGS | Sum of sold quantity × historical unit cost |
| Gross profit | Revenue − COGS |
| Operating expenses | Recognized dated expense facts, including payroll and marketing |
| Net profit | Gross profit − operating expenses; simplified before-tax/financing result |
| Profit margin | Net profit / revenue × 100 |
| AOV | Revenue / distinct orders |
| CAC | Marketing spend / attributed first-time customers whose first order falls in scope |
| Contribution ROI | (Attributed revenue − attributed COGS − spend) / spend × 100 |
| ROAS | Attributed revenue / spend; a multiple, not a percentage |
| Observed CLV | Cumulative recorded customer gross contribution through the selected end; no lifetime forecast |
| RFM | Recency in days, distinct-order frequency and monetary purchases at the reference date |
| Attrition | Departures in period / average opening and closing headcount × 100; not annualized |
| Inventory turnover | Period COGS / mean opening and closing inventory value reconstructed from movements |
| Supplier score | 60% on-time deliveries + 25% accepted-unit quality + 15% lead score; lead score=max(0,100−5×max(0,mean lead days−5)) |
| Retention | Previous 90-day purchasing cohort that purchases in the subsequent 90 days; requires 180 days of history |
| Executive health | Equal-weight mean of available financial, customer, operational, workforce, marketing and supply-chain heuristic scores; coverage disclosed |

Marketing attribution is a subset of recognized revenue and must never be added to it. CLV is a proxy. Supplier/health weights are management assumptions, not learned probabilities. Executive formulas supersede the initial legacy dashboard's simpler health formula.

Forecasts use Ridge trend plus annual harmonics, with six-month holdout MAE/RMSE/R² and a seasonal-naive baseline. Displayed intervals use empirical holdout absolute errors and are approximate. Classifiers use temporal holdouts and accuracy/precision/recall/F1/ROC-AUC only when defined. Undefined precision is null; low attrition recall is displayed rather than hidden. K-Means uses silhouette, not classification accuracy.

The scenario engine has six scenarios with historical baselines and visible assumptions. See SCENARIO_SIMULATOR.md; older three-input simulator calculations remain for backward compatibility. See EXECUTIVE.md, DATA_ENGINEERING.md and PREDICTIVE_ANALYTICS.md for lineage and scope.
