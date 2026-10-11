# SMARTBIZ 360 — Security Patch

This is a source-only patch for the uploaded SMARTBIZ 360 project. Paths inside this ZIP are relative to the existing project root. Extract/overlay into your `smartbiz360` folder and replace files when prompted.

## Included

- `backend/app/auth.py` — short-lived JWTs with issuer/audience validation, active-account checks, and token-version revocation.
- `backend/app/models.py` — correct SQLAlchemy mapping of `User.active` and `User.token_version`.
- `backend/app/main.py` — hardened login, logout endpoint, explicit CORS policy, admin router registration, and sanitized unexpected-error responses.
- `backend/app/security_audit.py` — structured security events and request-level audit middleware.
- `backend/app/admin.py` — server-protected user management, roles, system overview, and audit APIs.
- `frontend/src/App.tsx` — refreshes the session from `/api/auth/me`, checks page permissions, and calls server logout.
- `frontend/src/AdminPage.tsx` — Administration page for accounts, roles, system statistics, and audit events.
- `tests/test_security_admin.py` — security/authentication regression tests.
- `database/migrations/versions/0007_security.py` — the migration already present in your uploaded project, included unchanged for reference.

## Apply safely (Windows / PowerShell)

1. Stop the backend and frontend.
2. Keep your existing `.env` file private. This patch does **not** include or replace `.env`.
3. Back up the database identified by `DATABASE_URL` in your `.env`. If it points to `data/smartbiz.db`, for example:

   ```powershell
   Copy-Item .\data\smartbiz.db .\data\smartbiz-before-security.sqlite
   ```

4. Extract this ZIP into the project root, overlaying the same paths.
5. From the project root, with the project's Python environment active, run:

   ```powershell
   python -m alembic -c backend/alembic.ini upgrade head
   python -m pytest tests/test_api.py tests/test_security_admin.py -q
   ```

   Verify `DATABASE_URL` points at the intended database before running the migration. The migration was tested against a copy of the database supplied in your ZIP; it advanced from revision `0002` to `0007` without changing the source database.

6. On the machine where you'll run the frontend, install dependencies for that operating system and build:

   ```powershell
   cd frontend
   npm ci
   npm run build
   ```

   Then start it with your usual `npm run dev` command. If `npm ci` reports a lockfile issue, use `npm install` and retry.

7. Restart the backend and sign in again. Tokens issued before this change lack the required JWT claims and will be rejected. Access tokens expire after 30 minutes; logout, password reset, account deactivation, and role/email changes revoke existing sessions for that account.

## Important security note

The uploaded archive contained a `.env` file with non-placeholder values. It was intentionally excluded from this patch. If any value in that file is a real credential or secret, rotate it before sharing/deploying and do not put `.env` into future ZIPs or source control.

## Validation performed here

- Python syntax compilation: passed for the updated Python files.
- `tests/test_api.py` + `tests/test_security_admin.py`: **30 passed** in an isolated test database. This container lacked `pwdlib` and could not reach package servers, so the test process used a temporary, Argon2-backed compatibility shim for the `pwdlib` API; the shim is **not** included in the patch. Re-run tests in your normal environment with the dependencies from `backend/requirements.txt` installed.
- TypeScript project check (`tsc -b`): passed.
- Alembic migration on a copy of the uploaded SQLite database: reached revision `0007`; `active`, `token_version`, and `security_events` were present.
- Full repository test suite: did not finish within the available time limit, so it is not marked as fully verified.
- Vite production build: blocked in this Linux container because the uploaded `node_modules` lacked the platform-specific `@rollup/rollup-linux-x64-gnu` optional dependency. Reinstalling frontend dependencies on the target machine should resolve the platform mismatch.
