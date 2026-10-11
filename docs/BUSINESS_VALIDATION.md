# Executed business-module validation

Verified on 2026-10-09.

- Running API health reports PostgreSQL and 12,000 orders; live application is http://localhost:5173.
- All 65 backend integration/data tests passed on isolated PostgreSQL database smartbiz_test. The fixture clears only that explicitly named test database before deterministic seeding. Business tests cover all 12 dashboards and CSV exports, empty reporting periods, calculation/filter reconciliation, strategic/knowledge/compliance persistence, input validation and Excel/PDF signatures. Existing authentication/authorization and data-engineering tests also passed.
- Frontend: 2 tests passed; TypeScript and Vite production build passed. Vite reports a non-blocking 706 KB bundle warning. TestClient emits a dependency deprecation warning.
- Browser: all 12 main module routes rendered their KPIs, charts and tables. Sales branch filter changed the aggregate to 3,646 Bengaluru orders. A knowledge FAQ was saved through the form and found through repository search, confirming frontend-to-PostgreSQL persistence.
- PostgreSQL migration exposed Decimal/float aggregate incompatibilities in customer and campaign helpers; these were corrected. Empty-period dataframes now retain required columns. Repeated PostgreSQL test runs now reset their isolated fixtures, preventing stale randomized login credentials.
- Local PostgreSQL start helper successfully detected the already running cluster. The new server-start branch has not been exercised by stopping the user's running app.
- Full current data reconciliation is in postgres-data-quality.json. Original SQLite file is preserved.

Reproduce backend verification with a configured, disposable PostgreSQL database named smartbiz_test and SMARTBIZ_TEST_DATABASE_URL set to its connection URL: `python -m pytest tests -q`. Without this variable tests use a temporary SQLite database. For frontend run `npm test` and `npm run build` from frontend.

Browser checks were executed interactively; they are not an automated end-to-end test suite. Native PostgreSQL is verified; Docker Compose was not executed on this workstation.
