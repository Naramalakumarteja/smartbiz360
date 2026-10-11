# Copilot validation — 10 October 2026

- Migration 0005 applied to the local PostgreSQL database; conversations survive service restarts.
- Focused initial suite: 32 tests passed on SQLite, covering intents, calendar comparisons, profit reconciliation, history ownership, validation, unavailable models, model snapshots, optional LLM output validation and timeout recovery.
- Live PostgreSQL HTTP smoke checks: all 14 questions succeeded and their private history snapshots reloaded. Run `python scripts/verify_copilot.py` while the API is running. It creates test conversations for the demo admin and never enables external AI. See [saved responses](copilot-http-examples.json).
- Browser: signed in, submitted profit/risk questions, inspected the profit bridge and expense/product tables, reloaded a saved conversation after a service restart, and followed its Finance dashboard link. Fixed the welcome panel inheriting the global header height. [UI evidence](copilot-answer.png).
- Frontend tests: 2 passed. TypeScript/Vite build succeeded. The existing bundle-size warning remains (~753 KB before gzip).
- No live external LLM call was made. Success, invalid selection, missing configuration and timeout were exercised using mocked provider responses. Optional mode only prioritizes verified evidence/actions.

The risk scan uses full customer purchase history through the reference end, not just selected-month purchases. In June 2026 it reports 584 inactivity/no-purchase indicators, 35 low-stock positions and 84.62% supplier on-time receipts. These management review indicators do not establish causes or a single biggest expected loss.

Limitations: natural-language entity filters are not supported; linked dashboards retain their own date/filter controls. Relative dates are anchored to the latest recorded sale. Predictive answers identify their stored model snapshot separately from the requested period. No legal conclusions or automated employment decisions are produced.

Development-browser note: Vite reported a WebSocket/HMR connection error in the embedded browser. Explicit reloads loaded the latest UI; production build and HTTP/API interactions succeeded. This affects automatic development refresh, not the copilot's request/response flow.

Full PostgreSQL regression: **134 passed** in 237.70 seconds, including the 32 copilot checks and existing data, business, predictive and scenario tests. One upstream Starlette/httpx deprecation warning; no failures. Final production build also passed after the layout correction.
