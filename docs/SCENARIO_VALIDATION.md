# Scenario simulator validation

Validated on 10 October 2026 against native PostgreSQL 16 at the configured local endpoint. Runtime business data remains in `smartbiz`; automated tests use the separately seeded `smartbiz_test` database.

## Completed checks

- Live authenticated HTTP previews succeeded for all six types: price +10%; marketing budget +20%; supplier 2 / product 1 with purchase-cost -5%; inventory policy 100 safety / 500 reorder / 1,000 target; two hires; and combined price +5%, budget +10%, two hires.
- Saved combined scenario ID 1, reloaded it, checked all 32 metrics against the saved response, and exported its CSV with assumptions and source notes. Example artifacts: [JSON](scenario-example.json), [CSV](scenario-example.csv).
- Frontend: `npm test` passed 2 tests. `npm run build` passed TypeScript and Vite production compilation. Vite reports a non-blocking 747 KB JavaScript bundle-size warning.
- Full PostgreSQL regression: **102 passed** in 272.32 seconds, including all 22 scenario tests, existing API/business/data checks and predictive pipelines. One upstream Starlette/httpx deprecation warning; no failures. Command: workspace Python `work/test_postgres.py` (runs `pytest tests -q --tb=short` against `smartbiz_test`).
- Scenario checks cover neutral inputs for all six types, price arithmetic and scope isolation, marketing/custom overlap without double-counting, zero-budget ROI handling, inventory service monotonicity, workforce cost/capacity, invalid inputs, saved snapshots, CSV formula escaping and owner-only access. All 22 focused checks also passed on SQLite.

## Saved example

One-month scenario, reference 1 July 2025 through 30 June 2026. Assumptions: all products, price +5%, elasticity -1, marketing +10%, proportional marketing response, two immediate hires at the historical mean salary.

| Metric (INR) | Baseline | Scenario | Difference |
|---|---:|---:|---:|
| Company revenue | 24,891,544.11 | 26,142,785.85 | 1,251,241.74 |
| Modeled operating cost | 6,636,118.67 | 6,775,029.54 | 138,910.87 |
| Profit after modeled changes | 2,521,822.31 | 3,631,330.01 | 1,109,507.70 |

These values are calculated from database records and stated assumptions. They are scenario estimates, not guaranteed outcomes or causal predictions.

## Verification limitation

Interactive browser verification was interrupted when browser security policy denied access to the restarted local application. No successful rendered-chart, click-through, screenshot or browser-download verification is claimed for this release. API preview/save/reload/export and frontend compilation were checked independently. The Scenario simulator route remains `#/simulations`.
