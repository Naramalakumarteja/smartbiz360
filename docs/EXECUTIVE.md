# Executive experience

The Overview route uses GET /api/executive backed by PostgreSQL business records and the latest saved revenue model. Cross-domain access follows the existing executive/analyst Copilot permission boundary; department managers see authorized dashboard shortcuts instead.

Default period: latest observed quarter. Complete calendar-month selections compare the same number of immediately preceding months; partial selections compare equal days. Missing complete prior history and zero denominators return unavailable. Trend lines show six calendar months (forecast shows future months). Customers means purchasing customers. Retention requires 180 days of recorded history and measures the prior 90-day cohort returning in the next 90 days.

Profit = revenue minus item-level COGS minus operating expenses. Marketing ROI uses attributed gross contribution less marketing spend, divided by spend; it is not causal lift. Inventory turnover uses reconstructed opening/closing stock at recorded product cost. Attrition uses departures divided by mean opening/closing headcount. Turnover and attrition are period rates, not annualized.

Health is the equal-weight mean of available domain scores, with coverage displayed. Financial: margin / 15% target. Customer: retention. Operational: percentage of product/warehouse positions above reorder point. Workforce: 100 minus five times attrition percentage. Marketing: 50 plus ROI/2. Supply chain: mean supplier score, weighted 60% on-time receipts, 25% accepted quality, 15% lead-time score (100 minus five points per day beyond five days). All scores clipped to 0–100. These targets are transparent management assumptions, not fitted probabilities. Positive domains score at least 70; lower scores are investigation areas.

Alerts provide evidence, severity, as-of date, suggested action and dashboard links. Thresholds are disclosed in the UI. Contract reminders are relative to selected data date, not the computer clock. Supplier and customer rankings are based on observed behavior, not employment or legal decisions.

The forecast uses the latest stored model independently of historical date filters. Previous forecast means a prior model version's estimate for the same target month; unavailable without a comparable version. Forecast ranges are approximate. Report export downloads the existing P&L business PDF for the selected period. Module shortcuts carry those dates into their dashboards.

## Verification

- Full PostgreSQL regression suite: 136 passed.
- After final backend corrections: 3 focused PostgreSQL executive tests passed, including independent SQL revenue/expense reconciliation and product-name regression.
- Frontend unit tests: 2 passed; TypeScript and Vite production build passed (existing bundle-size advisory).
- Browser checked desktop layout, actual KPI values and all eight quick-action controls; responsive checks documented alongside screenshots.

Run from workspace root: `work/venv/Scripts/python.exe work/test_postgres.py tests/test_executive.py`. Frontend: `npm --prefix outputs/smartbiz360/frontend run build`.

Browser validation: desktop 1440×1000 and mobile 390×844 inspected. No page-level horizontal overflow at mobile width (document 375px, viewport 390px). All eight quick actions navigated/downloaded successfully; business links retain April–June dates. Ranking selection rendered department records. Generated PDF verified with PDF header, nonempty content and EOF marker. Screenshots: executive-dashboard.png and executive-mobile.png.
Forecast horizon changed to 3 months and verified in the browser; High severity filter removed Medium alerts. Temporary viewport override was reset.
