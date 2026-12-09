# Administration, security and audit

## Implemented behavior

- Login verifies Argon2 password hashes; unknown accounts use a dummy hash and return the same failure message.
- HS256 JWTs require subject, issue/expiry dates, issuer, audience, unique token ID and integer session version. Expiry is 30 minutes. Roles are read from PostgreSQL on each request, not trusted from the token.
- Logout revokes all sessions for that account. Password reset and changes to role, active status or email also increment the session version. Inactive accounts cannot sign in.
- Frontend waits for `/api/auth/me` before rendering protected workspaces; sidebar and route guards use server-issued module permissions. Backend independently authorizes each operation.
- ADMIN exclusively manages users and reads administration statistics/audit history. Other roles retain their configured business modules. Cross-business summaries require executive/analyst access, including the legacy summary route.
- Admin can create users, edit email/role/status, deactivate users and reset passwords. Passwords must be 12–128 characters. Email addresses are normalized and unique. The last active administrator cannot be removed or demoted. Locked user rows are refreshed before session-version changes.
- Administration shows user accounts, roles/modules, database reachability, database counts, activity/failed/denied counts over the preceding 24 hours, and paginated audit history with a result filter and actor email.

## Login throttling

- Failed login attempts are scoped to the normalized email and the ASGI client address. The compound identifier is HMAC-hashed with the server JWT secret before it is used as a storage key; plaintext email addresses are not stored in the throttle backend.
- Eight failed attempts in a 15-minute window trigger HTTP 429 with a `Retry-After` header. A successful login clears the corresponding counter.
- Set `REDIS_URL` to a private Redis/Valkey connection URL in hosted deployments so counters are shared across workers and survive application restarts.
- If `REDIS_URL` is blank, the app uses a bounded process-local fallback for local development or a single process. Those counters reset when the process restarts and are not shared across instances.
- The current Render Key Value resource uses the free plan with persistence disabled, so rate-limit counters can reset if that datastore itself restarts or is recreated. Treat this as abuse throttling, not a durable security audit log.
- If `REDIS_URL` is explicitly configured but the Redis service is unavailable, login fails closed with HTTP 503 rather than silently falling back to weaker protection.

## Audit semantics

`security_events` stores UTC timestamp, actor ID (nullable for anonymous requests), action, module, entity, result and request ID. Passwords, tokens and request bodies are never stored in these events. The API exposes actor email from the current user record.

The request-bound SQLAlchemy session adds a structured event before commit. Authentication and administration handlers and business-record helpers supply more specific events. The listener avoids duplicates. Audit insert failure rolls back the business transaction. SQL-based business edits explicitly identify their record; newly created ORM entities record generated IDs. Offline seed/ML sessions have no HTTP request and do not produce management activity events.

Events cover login success/failure, logout, business record creation/update, report generation/trash/restore, scenario preview/save, notifications and administrative changes. Downloads/exports and denied/failed requests are recorded by request middleware. Middleware logging is best effort when the database itself is unavailable; it logs persistence failures on the server. Audit history is read-only through the API; it is not a cryptographically tamper-proof ledger against database administrators.

## Configuration and activation

- Keep `.env` private and excluded from version control. `JWT_SECRET` must be at least 32 characters; use a randomly generated value. Changing it invalidates existing JWTs.
- Configure `REDIS_URL` for shared login-failure throttling in hosted deployments; never commit the Redis connection URL.
- Configure explicit `CORS_ORIGINS`. Wildcard origins are rejected. Authentication uses Bearer headers, not ambient cookies.
- Database queries use SQLAlchemy expressions/bound parameters. Dynamic analytical table choices are allowlisted. Validation responses omit submitted input. Unexpected errors return a generic message; diagnostics remain in server logs.
- Apply `python -m alembic -c backend/alembic.ini upgrade head` from the project root. Existing installation already has migration 0007; these follow-up fixes require no new migration.
- Restart an already-running backend to load Python changes. Vite reloads frontend changes automatically. Sign out and sign back in if an older browser session has stale permissions.
- Production HTTPS, secret distribution/rotation, Redis availability, backup retention and infrastructure-level rate limiting remain deployment responsibilities. This local implementation is not a claim of independent penetration testing or production certification.

## Verification

Validation on 2026-10-11: full isolated PostgreSQL suite **172 passed** (297.91 seconds); frontend **2 tests passed**; TypeScript/Vite production build passed. A Starlette/httpx deprecation warning and the existing Vite bundle-size advisory remain non-failing. The successful PostgreSQL run used a fresh `--basetemp` under the workspace because the sandbox's system temporary directory denied pytest setup. After restarting the backend and frontend as hidden processes, live health, login, users, roles, audit and overview endpoints returned HTTP 200. The overview confirmed the latest security changes were loaded; unauthenticated administration returned HTTP 401, and the frontend returned HTTP 200. PostgreSQL remained healthy with 12,000 orders. Browser inspection is pending site-access permission.

Run `python -m pytest tests -q`. For PostgreSQL, set `SMARTBIZ_TEST_DATABASE_URL` to the isolated database named exactly `smartbiz_test`; the fixture intentionally clears only that test database. Never use the application database for tests.

`test_security_admin.py` and `test_security_complete.py` verify user lifecycle, role enforcement, hashing, logout/password/role revocation, last-admin protection, JWT expiry/tampering/claims, duplicate handling, validation redaction, injection-shaped input, CORS, structured audit event coverage and atomic rollback when audit persistence fails. Existing module/report/scenario tests exercise their routes and workflows.

Run frontend `npm test` and `npm run build`. Browser acceptance checks: open Administration, inspect/edit a disposable user, filter events, and verify a restricted role cannot open the admin workspace through its hash URL. Automated visual inspection in this session is blocked by the user's saved browser-access policy; do not claim it passed.
