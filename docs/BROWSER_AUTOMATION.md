# Browser automation for SMARTBIZ 360

SMARTBIZ 360 supports browser-driven testing with Playwright. The automation uses visible labels and stable `data-testid` hooks; it does **not** bypass login, permissions, or role checks.

## Run it locally

From the repository root, install the browser dependency and Chromium:

```powershell
python -m pip install -r automation/browser/requirements.txt
python -m playwright install chromium
$env:SMARTBIZ_E2E_BASE_URL = "https://smartbiz360.pages.dev"
python automation/browser/run_browser_smoke.py
```

The public smoke test verifies the login page. To run authenticated checks, set environment variables in your terminal (never save them into a tracked file):

```powershell
$env:SMARTBIZ_E2E_EMAIL = "your-dedicated-test-account@example.com"
$env:SMARTBIZ_E2E_PASSWORD = "<test account password>"
$env:SMARTBIZ_E2E_ROLE = "ADMIN" # only for the admin profile journey
python automation/browser/run_browser_smoke.py
```

Use a dedicated test account with synthetic/demo data, not a personal production credential. Clear the variables when finished with `Remove-Item Env:SMARTBIZ_E2E_EMAIL`, `Remove-Item Env:SMARTBIZ_E2E_PASSWORD`, and `Remove-Item Env:SMARTBIZ_E2E_ROLE`.

Authenticated checks cover successful login, the once-per-day quote popup and dismiss action, Settings navigation, theme persistence, and—only when `SMARTBIZ_E2E_ROLE=ADMIN`—the admin-only Profile Studio and animation choices. A fresh browser context is used so the daily quote can appear naturally.

## GitHub Actions

The CI workflow runs the public browser smoke test on the configured Cloudflare Pages URL. Authenticated checks are automatically enabled only if the repository has the Actions secrets `SMARTBIZ_E2E_EMAIL` and `SMARTBIZ_E2E_PASSWORD`. Set repository variable `SMARTBIZ_E2E_ROLE` to `ADMIN` only when that test credential is an admin account. Secrets are read at run time; do not add credentials to source code, `.env`, workflow literals or screenshots.

Before enabling authenticated CI journeys, verify Cloudflare Pages has published the matching frontend features. The script intentionally fails if a configured authenticated account cannot complete the expected journey, so missing frontend deployment is visible.

## Safe usage

- This is UI-level browser automation; normal server authentication, authorization, CORS and role-based behavior remain enabled.
- The browser will access the configured base URL. It does not store browser passwords or bypass CAPTCHA/MFA.
- Avoid automation of destructive admin actions against production. The included checks only read the UI, change a local theme preference, dismiss the quote, and switch the in-memory profile effect.
- The default target is `https://smartbiz360.pages.dev`; override it with `SMARTBIZ_E2E_BASE_URL` for a staging or preview environment.
