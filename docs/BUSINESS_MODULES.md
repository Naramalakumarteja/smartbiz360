# Business module implementation

The running application uses PostgreSQL 16 at 127.0.0.1:55432. All dashboards query persisted synthetic enterprise facts for Nexora; no dashboard values are static mock responses. Default period: 2024-01-01 through 2026-06-30, INR excluding tax. The original SQLite database is retained.

## Routes and coverage

Every route has KPIs, charts, dataset tables, record search/sort, date filters, loading/error/retry/empty states and CSV/XLSX/PDF export. Dimension filters are supplied where relevant to the underlying facts.

| Sidebar / route | Implemented analysis |
|---|---|
| Sales / #/sales | Revenue, orders, units, AOV, growth, margin; daily/monthly trends, categories, branches, channels and top/bottom products |
| Customers / #/customers | Profiles, purchase history, observed CLV, repeat purchasing, trailing retention, churn indicators and six RFM segments |
| Finance / #/finance | P&L, revenue, COGS, expenses, gross/net profit, margins, budget variance, cash flow and financial ratios |
| People & HR / #/hr | Employee directory, active headcount, attrition, salaries, departments, attendance, performance, satisfaction and training completion |
| Marketing / #/marketing | Campaign spend, captured leads, attributed orders/revenue, acquisition cost, contribution ROI and ROAS |
| Digital marketing / #/digital-marketing | Impressions, clicks, CTR, traffic, leads, conversions, channel performance and funnel |
| Operations / #/operations | Order demand, configured capacity/utilization, throughput, inventory, fulfillment and efficiency |
| Supply chain / #/supply-chain | Supplier scorecards, lead time, delivery/quality, logistics costs, shipments and stock movements |
| Strategy / #/strategy | Editable SWOT, objectives and initiatives; BCG scenario, balanced scorecard and strategic KPIs |
| Leadership / #/leadership | Team performance, goals/productivity, engagement, health and department comparison |
| Knowledge / #/knowledge | Persisted documents, metadata, categories, FAQ, best practices and full-record search; add/edit forms |
| Compliance / #/compliance | Controls, contracts, ownership, risk, due/expiry dates, status and in-app reminder alerts; add/edit controls |

## Calculation contracts

- Revenue equals order-item sales; gross profit is revenue minus product COGS. Net profit subtracts operating expenses from gross profit. AOV divides revenue by order count. Zero denominators return unavailable, not infinity.
- Customer CLV is observed historical gross contribution, not predicted future lifetime value. RFM is evaluated as of the reporting end. Retention compares two adjacent 90-day purchase windows. Segments: Champions, Loyal, Potential Loyalists, New Customers, At Risk and Lost Customers; a segment may contain zero customers.
- Attrition uses exits during the period divided by average opening/closing active headcount. Attendance uses recorded scheduled days. Training completion includes outstanding assignments in the denominator.
- Campaign revenue follows persisted attribution; CAC divides spend by acquired customers. Contribution ROI is (attributed revenue - attributed COGS - spend) / spend; ROAS is revenue / spend. Funnel lead observations are deterministic synthetic facts stored in campaign_leads.
- Cash flow follows dated settlement transactions, independently of revenue recognition. Inventory is reconstructed from opening balances and movements up to the reporting end.
- Supplier score weights delivery 60%, accepted-unit quality 25% and lead-time performance 15%. It is a disclosed management heuristic. Existing seed receipts have no rejected units, so quality can be 100%.
- Retail operations measure order processing, not manufacturing production. Capacity is an explicit saved planning input.
- BCG uses illustrative saved competitor benchmarks and internal trailing sales growth as a market-growth proxy. It is a scenario, not a claim of externally verified market share. ADMIN/EXECUTIVE can edit assumptions. Balanced scorecard targets are also persisted assumptions.
- Compliance alerts are calculated relative to the reporting end date and reminder window. This is business compliance tracking, not legal advice or an email reminder service.

## API and persistence

`GET /api/business/{module}/dashboard` accepts start/end and relevant branch/department/category/channel filters. It returns typed KPIs, chart series, tables, notes and filter choices. `GET /api/business/{module}/export/{csv|xlsx|pdf}` applies the same scope. CSV exports the selected table (`dataset` index), XLSX all module tables and KPI/notes, PDF a summary. Table search is a client display filter, not an additional export predicate.

`POST /api/business/{strategy|knowledge|compliance}/records` and `PUT .../records/{id}` persist validated edits with audit records. `PUT /api/business/strategy/assumptions/{id}` changes authorized planning inputs. Endpoints enforce existing module role permissions. Invalid IDs, owners, dates and field ranges are rejected. Spreadsheet formula strings are escaped on export.

Migration 0003 adds strategic_records, document_metadata, compliance_tracking, business_assumptions, campaign_leads and training_assignments. `database.business_seed` creates deterministic initial workflow facts; full `database.seed` includes them. For an older populated database, run migrations then `python -m database.business_seed` before serving workflows.

## Local PostgreSQL

The workstation runtime was obtained from the [official EDB PostgreSQL binary distribution](https://www.enterprisedb.com/download-postgresql-binaries). Binaries/cluster live in workspace `work/postgres`; credentials remain in `.env`, outside source control. `scripts/start-postgres.ps1` starts that local cluster; `scripts/start-local.ps1` invokes it automatically for the delivered connection. Other machines should configure their PostgreSQL URL or use Compose as described in README. The local binary runtime is not bundled in this project folder.

The default fresh init_env script still supports a portable SQLite demo. To require PostgreSQL, configure DATABASE_URL before startup and confirm `/api/health` reports postgresql.

## Scale and future work

Dataframes and full table responses suit this synthetic demonstration. Very large production datasets need server-side aggregation/pagination. Document files/versioning, scheduled outbound reminders, production identity/TLS, CI and automated browser regression are future deployment work, not features claimed by this release.
