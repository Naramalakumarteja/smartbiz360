# Architecture

Enterprise data-layer update: see [DATA_ENGINEERING.md](DATA_ENGINEERING.md) for the expanded relational facts, frozen migration 0002, exact-paise ledger and new read models.

```mermaid
flowchart LR
    UI[React / TypeScript] --> API[FastAPI / JWT + role permissions]
    API --> Analytics[Pandas aggregates]
    Analytics --> ORM[SQLAlchemy]
    ORM --> DB[(PostgreSQL / local SQLite)]
    API --> ML[Seasonal regression]
    Analytics --> ML
    API --> Exports[CSV / Excel / PDF]
```

The service has no external AI dependency. The offline copilot uses constrained topic matching and backend-derived aggregate values. Backend secrets are loaded from environment variables or the root `.env` file; the frontend receives no database password or signing secret.

## Current relational foundation

Roles → users → documents, scenarios, notifications and audit logs. Departments and branches → employees. Segments → customers → orders. Categories and suppliers → products → order items. Orders → order items and shipments; suppliers → shipments. Branches → warehouses → inventory; products → inventory. Expenses, campaigns and compliance records are independent first-stage business records. Primary keys, lookup indexes, foreign keys and unique constraints protect the main relationships. SQLite explicitly enables foreign-key checks.

Orders and their lines are the canonical sales/revenue source. Enterprise revision 0002 adds one sales summary per order and one revenue-recognition record per sale; these represent the same business event and must not be added together. Historical unit price/cost snapshots live on each order line. Monetary values use floating-point management calculations rounded for display; a production accounting ledger should use decimal amounts and explicit currency/tax rules.

Alembic revision `0001` uses frozen schema metadata in `database/migrations/initial_schema.py`. Later model changes must use explicit incremental migration operations. Destructive downgrade is disabled. Seeding is transactional, uses fixed random seed 360, and revalidates a matching completed seed. A mismatched or partial dataset requires the explicit backed-up reset workflow.

## API map

| Route | Behavior |
|---|---|
| POST /api/auth/login | Argon2 check and 8-hour JWT |
| GET /api/auth/me | Current role and module permissions |
| GET /api/users | Admin-only directory without password hashes |
| GET /api/dashboard | Date-filtered executive metrics |
| GET /api/modules/{module} | Permission-gated department view |
| GET /api/forecasting | Full-history seasonal revenue baseline |
| GET/POST /api/simulations | Per-user scenario history / calculation and save |
| POST /api/copilot | Offline grounded topic answer |
| POST /api/knowledge | Persist knowledge document |
| GET /api/notifications | Current user's notifications |
| PATCH /api/notifications/{id} | Mark owned notification read |
| GET /api/reports/{csv,xlsx,pdf} | Download selected-period report |
| GET /api/health | Database connectivity and seeded order count |

Department view names match the navigation slugs, including `digital-marketing` and `supply-chain`. Snapshot views are capped at 150 rows and explicitly labeled; pagination and specialized endpoint contracts are later work. FastAPI exposes the complete generated API documentation at `/docs`.

## Deployment boundary

Local servers bind to loopback. Docker exposes development ports and uses Vite, not a production web server. Before public deployment add TLS, an appropriate reverse proxy, rate limits, stronger session lifecycle management, independent passwords and account administration, stricter accounting types, database backups, migration CI, telemetry, and production secret management. No third-party service receives seeded data.
