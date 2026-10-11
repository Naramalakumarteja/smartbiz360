# Enterprise data layer v2

The enterprise fixture covers **1 January 2024–30 June 2026**. It is generated from seed `360`, version `enterprise-v2`, and contains only fictional business records. See [data-quality.json](data-quality.json) for the executed checks, exact row counts and financial totals.

## Commands

Run from the SMARTBIZ 360 repository root with its Python environment active:

```sh
# Non-destructive schema upgrade, preserving existing business records
python -m alembic -c backend/alembic.ini upgrade head

# Pure generator: reproducible CSV files and a SHA-256 manifest, no DB writes
python -m database.generate --seed 360 --output data/generated

# Transactional insert on an empty database; validates before committing
python -m database.seed --seed 360

# Validate an existing database and write an audit artifact; nonzero exit on failure
python -m database.quality --output docs/data-quality.json

# Stop the API first. Back up, replace all app records, validate and commit atomically.
python -m database.reset --confirm-synthetic-reset --seed 360
```

`database.seed` is idempotent for the same completed seed: it revalidates instead of inserting duplicates. It refuses to combine a new fixture with a partial database, an older seed version, or a different seed. Reset is required for those cases. Regeneration also replaces demo users, scenarios and documents; the previous records are retained in the automatic backup. Passwords are regenerated from the existing `SEED_PASSWORD` setting. Salted password hashes are intentionally excluded from the deterministic business fingerprint.

Reset uses one transaction for deletion, insertion and validation. A validation failure rolls back to the previous data. SQLite backups use the native backup API and go into `data/backups/`. PostgreSQL reset requires `pg_dump` and writes a custom-format dump before making changes. No backup means no reset. PostgreSQL sequence counters are advanced after explicit fixture IDs so later inserts do not collide.

To restore a SQLite backup, stop the API, retain the current database if needed, and copy the chosen `.sqlite` backup over the configured database file. To restore a PostgreSQL custom dump, use `pg_restore` into an empty recovery database, verify it, and point the application there. Backups and CSV exports are excluded from Git and Docker contexts.

## Tables and grains

| Business area | Tables | Grain / linkage |
|---|---|---|
| Customer and product masters | customers, customer_segments, products, categories | Customer/product; categories match product families |
| Organization | branches, departments, warehouses, employees, teams, employee_employment | Employee lifecycle and fixed team assignment; warehouse belongs to branch |
| Commercial facts | orders, order_items, sales, revenues | Order; order/product line; one sales summary per order; one recognition record per sale |
| Procurement | suppliers, purchase_receipts, supplier_performance | Product/warehouse receipt; supplier/month observed performance |
| Inventory | inventory_movements, inventory_snapshots, inventory | Source-linked stock event; product/warehouse/month-end; closing balance |
| Fulfillment | shipments, logistics | One completed shipment per non-retail order; cost and supplier lineage |
| Accounting | expenses, financial_transactions, budgets | Accrued expense; cash settlement; department/category/month budget |
| Marketing | marketing_campaigns, campaign_periods, digital_campaign_metrics, website_metrics | Channel campaign/month; campaign/day; website/day |
| People | payroll, employee_attendance, employee_performance, employee_satisfaction, employee_training | Employee/month payroll; weekday attendance; monthly scores; training event |
| Leadership | team_performance | Team/month, derived from active employee observations |
| Governance | compliance_records, contracts, knowledge_documents | Monthly review; supplier/year agreement; department guidance |
| Pipeline | seed_runs | Version, seed, observation range, row count and business fingerprint |

The existing ORM and new SQLAlchemy Core tables share one metadata registry. Alembic `0002` adds the enterprise tables using a frozen schema definition, so future model edits do not alter historical migrations. New facts have foreign keys, indexed relationships and dates, natural-key uniqueness, and range/source-shape constraints. Validation also checks legacy tables where the initial schema did not enforce all domain constraints.

## Monetary rules and lineage

- New financial facts use **integer paise**, named `*_cents`. Existing API-compatible price and expense fields remain INR floats, generated with two decimals. Validation converts those values to paise with decimal arithmetic before comparison. UI read models convert paise back to INR.
- `sales.total_cents` is the order total: sum of quantity × historical item unit price. `sales.cost_cents` is the corresponding product cost. Product prices/costs are snapshots, not recalculated after a future catalog update.
- Every sale has one revenue recognition record for the same amount and date. Sales and revenue tables represent the same business event at different grains; **never add them together**.
- Net profit = recognized revenue − product cost − operating expenses. Payroll and training expenses match their source records; marketing expense matches campaign spend; logistics expense matches completed shipment cost.
- Closing stock = opening stock + received units − sold units. Each order line has one stock issue; each purchase receipt has one receipt movement. Monthly snapshots and closing inventory are independently reconciled from the movement ledger. Valuation uses constant product cost throughout this fixture.
- A purchase payment is a cash outflow, **not an additional operating expense**. Its cost enters profit through goods sold. Opening inventory is an opening asset and is not charged again during the historical period.
- Cash is settled separately: retail sales immediately, online sales after 2 days, marketplace sales after 14 days; payroll after 5 days, other expenses after 7 days, and procurement after 30 days. Only settlements through the cutoff are recorded. Unsettled balances become receivables/payables.
- Opening cash is ₹25 crore; it represents the opening balance, not historical revenue. The check enforces: `operating cash flow = net profit − receivables − change in inventory + payables`.
- No taxes, returns, receivable defaults, depreciation or borrowing are modeled in v2. Amounts are pre-tax management amounts, not statutory accounts.

## Deliberate patterns

- Growing demand, Q4 seasonality, modest weekend uplift, and unequal branch/channel volumes.
- A repeat-purchase high-value customer cohort, a cohort that stops purchasing in 2026, and customers acquired during 2025. Some customers have no purchases; RFM keeps them with frequency and monetary value zero and recency NULL.
- Consistently thin-margin products and slow-moving products with excess opening inventory.
- Four low-reliability suppliers. Their probability affects procurement lead time and customer delivery. Supplier scorecards summarize actual receipts rather than echoing the probability.
- Completed shipments choose the least reliable supplier among that order's actual products as the gating supplier. Retail orders have no delivery shipment; non-retail orders whose delivery falls after the cutoff remain unfulfilled in the snapshot.
- Replenishment is planned backwards from demand, including supplier lead time, to prevent impossible negative inventory. This is **anticipatory fixture planning**, not a simulation that predicts stockouts. Defect fields are reserved but zero in v2; rejected goods and write-offs are not modeled.
- Lower satisfaction and higher overtime are associated with voluntary departures. Attendance, training and monthly observations exist only during employment. Payroll is prorated to active calendar days; weekday attendance is separate and is not used to deduct unpaid leave in this simplified salary model. Monthly observation dates label periods, not a claim that a survey was recorded on the first day.
- Campaign spend and conversions vary by channel/month. Attribution is single-touch, restricted to non-retail orders, and cannot duplicate a sale across campaigns. Daily marketing totals exactly match attributed sales. Website revenue includes only the Online channel; campaign clicks can also refer to marketplace traffic.

## Analytical access

The existing module API now uses the new facts for Customers (RFM), Marketing (ROAS and contribution ROI), Finance (monthly cash flow), Digital Marketing (daily metrics), Leadership (team/month performance) and Supply Chain (observed supplier scorecards). Role checks remain unchanged. Other new facts can be queried through SQLAlchemy or the exported CSV files. `/api/data/quality` provides the full read-only validation report for administrators.

Contribution ROI = `(attributed revenue − attributed product cost − campaign spend) / campaign spend × 100`. ROAS is revenue/spend and is separately labeled. Neither is a causal estimate of advertising incrementality. Customer recency uses the selected end date; customers without purchases in the window have NULL recency.

## Validation and reproducibility

The validator checks required datasets, non-null fields, all modeled foreign keys, primary/natural-key duplicates, finite values, order/sales/revenue reconciliation, stock event coverage and running balances, month-end valuation, campaign and website totals, active employment coverage, payroll and team rollups, logistics lineage, cash settlement coverage and the accrual/cash bridge.

Tests deliberately corrupt one paise in revenue, payroll, campaigns and cash; alter stock; inject NULLs, duplicate keys and orphans; exercise database constraints; compare repeated generation fingerprints; and inject a reset failure to prove rollback and backup behavior.

The business-module release migrated this workstation to native PostgreSQL 16 on 127.0.0.1:55432, preserving the original SQLite file. PostgreSQL health, migration, full integration tests and live browser queries have now been verified. Docker Compose execution remains unverified. See BUSINESS_VALIDATION.md.
