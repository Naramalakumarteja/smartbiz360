# Business scenario simulator

The Scenario simulator sidebar (`#/simulations`) provides six database-backed scenario types: Price change, Marketing budget, Supplier change, Inventory policy, Workforce and Custom. No final revenue, cost, profit, demand, lead or capacity values are hard-coded.

## Workflow

Choose a scenario, product/category and reference period; edit assumptions; Run Simulation; inspect baseline/scenario/difference/percentage-change tables and charts; then Save scenario. Saved comparisons retain the original inputs, computed baseline, assumptions, risks, engine version and timestamp. Loading restores that snapshot. Changing an input clears the result so it cannot be mistaken for the current selection. Saving recomputes server-side rather than trusting browser-supplied results. Export comparison downloads CSV including assumptions, sources and risks.

Scenario records are private to their authenticated owner. Existing legacy scenarios remain in the database and appear marked Legacy; the old API remains compatible. New results use the existing simulation_scenarios JSON columns, so no schema migration is needed.

## Reference and projection

The default reference is the trailing 12 months ending at the last recorded sale. Choose at least 30 days within recorded history. A 1–12-month scenario projects historical daily run rate using 365.25/12 days per month. This is a transparent normalization assumption, not seasonal forecasting. Global dashboard dates are disabled on this page; use the builder's reference dates instead.

Company financial totals retain all unaffected business. Product/category inputs select the demand and unit-price/cost scope; campaign/channel and department are separate scopes. Amounts are INR excluding tax. A zero baseline produces an unavailable percentage change; changes in percentage-valued metrics are percentage points.

## Formulas and data sources

### Price

Selected quantities, sales and COGS come from historical order items. Demand multiplier = `(1 + price_change/100) ** elasticity`, optionally multiplied by `(1 + custom_demand_change/100)`. Scenario revenue uses changed demand and price; COGS follows quantities and any simultaneous unit-cost assumption. Gross margin is gross profit / sales.

Default elasticity -1 is an editable management assumption, NOT estimated causal elasticity. Fixed historical product prices cannot identify causal price sensitivity. Custom supports an additional independent demand assumption.

### Marketing

Historical campaign daily spend, captured leads and conversions are read from digital_campaign_metrics and campaign_leads. Attributed revenue/COGS/units use sales campaign IDs joined to order items. Response = `(1 + budget_change/100) ** marketing_response`; default exponent 1 means proportional response, below 1 means diminishing response. Historical conversion rate is held constant.

Campaign contribution ROI = `(attributed revenue - attributed COGS - spend) / spend`. Zero spend gives unavailable ROI. Attributed revenue is not an experimentally measured causal lift.

In Custom, the selected campaign's attributed line items are split into selected-product and other-product scopes. Price/demand effects apply only to the selected portion, and campaign response is applied once. This prevents simply adding overlapping revenue increases twice.

### Supplier

Select one product and an alternative supplier. Compare observed receipt lead time/on-time delivery and accepted-unit quality from supplier performance. Alternative purchase-price change is a user quote assumption relative to the selected product's historically sold unit cost. No alternative-product quote, compatibility or spare capacity is fabricated.

Logistics uses actual company fulfillment cost divided by sold units as a disclosed per-unit proxy. User logistics change modifies this proxy. It is NOT an observed inbound supplier freight quote. Margin after this proxy is shown separately from gross margin. Quality/reliability cause risk flags, not automatic demand increases or invented defect costs.

### Inventory

Policy changes require a single product to avoid substituting unrelated stock. As-of stock is reconstructed from movements. Reorder points come from inventory records; inferred safety stock is `max(0, reorder - mean daily units × mean supplier lead days)`. Baseline target is `max(as-of stock, reorder)` because no historical target policy is recorded.

Require target ≥ reorder ≥ safety. Average inventory proxy = `(safety + target)/2`. Carrying charge = average units × unit cost × annual carrying rate × months/12. The default 20% rate is an explicit editable assumption. Only the incremental carrying-cost change affects company profit; inventory capital is reported separately.

Service level is the fraction of historical rolling lead-time demand windows covered by `min(reorder,target)`, after applying modeled demand. Stock-out diagnostic is its complement. These are empirical scenario measures, not calibrated future probabilities. Safety alone changes carrying cost but need not change service when the reorder trigger is unchanged.

Ending stock and unmet demand assume no future receipts after starting stock (or the explicitly selected target). Multi-product diagnostics pool units and may hide SKU shortages; they are labeled as such. Policy changes require one SKU.

### Workforce

Headcount = employees active at reference end in the selected department. Monthly salary = observed mean contractual salary of those employees. New cost = `(headcount + hires - exits) × mean salary × salary multiplier × months`. Exits cannot exceed baseline headcount.

Capacity is completed goals per employee-month from employee_performance, multiplied by headcount/horizon and the optional productivity assumption. This is a department productivity proxy, not manufacturing output. Workforce changes affect cost/capacity but do not create automatic sales. Hires/exits are immediate; benefits, recruitment, severance and ramp-up costs are excluded and disclosed.

## Risk indicators

Configured management thresholds are disclosed: empirical coverage below 95% is Medium and below 80% is High; supplier on-time delivery below 90% is flagged. Negative profit, large assumption changes, supplier qualification and workforce transition are also flagged. Absence of a threshold breach does not mean risk-free.

## API

- GET `/api/scenario-lab/options`
- POST `/api/scenario-lab/preview`
- POST `/api/scenario-lab/saved`
- GET `/api/scenario-lab/saved`
- GET `/api/scenario-lab/saved/{id}`
- GET `/api/scenario-lab/saved/{id}/export`

Existing simulations role permissions apply. Inputs reject non-finite/out-of-range values, incompatible scopes, unobserved reference periods and invalid policy relationships. The engine is in analytics/scenarios.py; API in backend/app/scenario_lab.py; UI in frontend/src/ScenarioPage.tsx.

Run `python -m pytest tests/test_scenario_lab.py -q` for focused verification. Set SMARTBIZ_TEST_DATABASE_URL to an isolated database named smartbiz_test for PostgreSQL tests; it is cleared and seeded by the fixture. Never point it at the business database.
