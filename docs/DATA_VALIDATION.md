# Data-layer validation

Validated on 9 October 2026. The configured local SQLite database was backed up, migrated to revision 0002, regenerated, and validated. Both application services are running. PostgreSQL/Docker execution remains untested on this host.

**Result: 350,999 row-level and aggregate checks passed; no reconciliation failures.**

The backend integration and data-engineering suite passed 37 tests. Live API checks passed for authentication, database health, executive totals, customer RFM, campaign ROI, monthly cash flow, digital metrics, team performance and supplier performance. The frontend returned HTTP 200.

Schema: 44 application tables; 273,930 total records at validation, including runtime/auth records. History: 2024-01-01 through 2026-06-30.

| Measure | Result |
|---|---|
| Revenue | INR 648,868,007.63 |
| Cost of goods sold | INR 409,433,523.15 |
| Operating expenses | INR 195,067,572.01 |
| Net profit (pre-tax) | INR 44,366,912.47 |
| Average order value | INR 54,072.33 |
| Closing inventory value | INR 158,341,189.70 |
| Accounts receivable | INR 2,624,204.36 |
| Accounts payable | INR 12,885,666.25 |
| Opening cash | INR 250,000,000.00 |
| Closing cash | INR 259,190,186.26 |
| Operating cash flow | INR 9,190,186.26 |
| Orders | 12,000 |
| Registered customers | 1,200 |
| Purchasing customers | 1,179 |
| Employees | 120 |
| Active employees | 105 |

## Reconciliation evidence

- Every order line rolls into exactly one sales summary, and every sale into one equal revenue recognition record.
- Every sold unit issues stock; every receipt adds stock. No negative running stock balances. Monthly snapshots and final inventory match the movement ledger.
- Payroll, training, marketing and logistics reconcile to operating expenses.
- Cash receipts/payments reconcile to their source amounts, and unsettled balances remain AR/AP.
- Operating cash flow reconciles exactly to profit minus receivables minus change in inventory plus payables.
- Repeating seed 360 produces the same business fingerprint; seed 361 produces a different fingerprint.
- Injected corruption is detected, and an injected reset failure preserves the prior data and creates a backup.

## Files

- [Full machine-readable report](data-quality.json)
- [Data engineering guide and regeneration commands](DATA_ENGINEERING.md)
- Generated CSVs and manifest: `../data/generated/`
- Pre-reset backups: `../data/backups/`

Known non-failing diagnostic: the test stack reports an upstream Starlette/HTTPX TestClient deprecation warning.
