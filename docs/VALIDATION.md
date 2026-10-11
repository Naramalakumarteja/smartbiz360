# Validation record

Validated on 8 October 2026 in the Windows delivery workspace.

| Check | Result |
|---|---|
| Alembic upgrade on local database | Passed |
| Frozen initial migration on isolated test database | Passed |
| Deterministic seed and repeat-seed idempotency | Passed |
| Backend API tests | 23 passed |
| Frontend unit tests | 2 passed |
| TypeScript and Vite production build | Passed |
| npm audit following test-runner upgrade | 0 vulnerabilities reported |
| FastAPI startup | Passed, loopback port 8000 |
| Vite startup and HTTP response | Passed, loopback port 5173, HTTP 200 |
| Database live health | status ok, SQLite, 12,000 orders |
| Browser sign-in and executive dashboard | Passed |
| Browser scenario calculate/save | Passed; 5% price change produced a saved result |
| Browser offline copilot | Passed; returned database-derived profit and margin |
| PostgreSQL server runtime | Not tested; runtime unavailable on this host |
| Docker Compose runtime | Not tested; Docker unavailable on this host |

Seeded counts: 1,200 customers; 120 employees; 120 products; 24 suppliers; 12,000 orders; **35,909 order items**; 4,000 shipments; 600 product/warehouse inventory rows.

Known non-blocking diagnostics: the Vite bundle exceeds its default 500 kB advisory threshold because charts are included in the initial bundle; code splitting remains an optimization. The backend test stack emits upstream deprecation notices for Starlette's HTTPX TestClient integration and Alembic's legacy path-separator default. No test failures were present. Responsive CSS is implemented; exhaustive viewport/accessibility regression testing is not yet complete.

This release verifies local demo behavior. It does not establish production readiness or PostgreSQL runtime compatibility; perform the separate PostgreSQL/Compose smoke test described in README before a deployment or presentation using that stack.
