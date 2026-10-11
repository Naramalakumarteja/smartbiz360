# Free-tier deployment notes

Target architecture: Cloudflare Pages (frontend) -> Render Free (FastAPI) -> Neon Free (PostgreSQL).

## Safety and costs

- This project stays on free plans. Do not select paid plan types or add-ons.
- Keep the GitHub repository private.
- Set credentials only in provider environment settings. Never commit `.env`, paste secrets into issues/PRs, or add credentials to `VITE_*` variables.
- The Render blueprint below disables automatic deploys. Review configuration and environment values before starting a deploy.
- No Cloudflare Pages project or live Render service is assumed to exist.

## Render backend

The `render.yaml` Blueprint defines a free Singapore-region Python web service for the FastAPI app. Its build step installs requirements and runs `scripts.prepare_demo`, which applies migrations and safely seeds or validates the synthetic demo data. The script deliberately refuses to mix seed data with an unexpected partial database.

During first setup, set these environment variables in Render's environment settings:

- `DATABASE_URL`: Neon connection URI using the SQLAlchemy driver prefix `postgresql+psycopg://`. Preserve Neon's SSL parameters. Do not share the connection URI in chat.
- `JWT_SECRET`: Render-generated secret (at least 32 characters).
- `SEED_PASSWORD`: Render-generated strong password used only to hash initial demo accounts. Keep it private; log in using the generated password from the secure provider dashboard.
- `CORS_ORIGINS`: the exact Cloudflare Pages origin, e.g. `https://your-project.pages.dev`; no path and no trailing slash. Use the actual assigned host, not this example.
- `OPENAI_API_KEY`: optional; leave unset if the deterministic Copilot is sufficient.
- `COPILOT_LLM_MODEL`: optional; not needed when the API key is unset.

The health check is `/api/health`. The free Render service may sleep while idle and has an ephemeral runtime filesystem; do not treat local files as persistent user data. The model bundle is built from trusted repository code/data via `scripts.prepare_demo`; predictions should be checked after a successful deploy, especially campaign estimates that load the local bundle. Rebuilds may retrain missing local artifacts.

Do not create a Render PostgreSQL instance. Neon is the selected database provider.

## Cloudflare Pages frontend

After the local Nexora branding assets have been safely synchronized to the private repository, create or connect a Pages project with:

- Repository: `Naramalakumarteja/smartbiz360`
- Production branch: the reviewed deployment branch until the changes are merged safely
- Root directory: `frontend`
- Build command: `npm run build`
- Build output directory: `dist`
- Build environment variable: `VITE_API_BASE_URL=https://YOUR-ACTUAL-RENDER-SERVICE.onrender.com/api`

Replace the sample host with the real backend hostname. This variable is public by design; never place secrets in it. Once Pages allocates the actual `pages.dev` URL, make sure Render `CORS_ORIGINS` matches it exactly.

## Validation before public launch

1. Build frontend and run `npm test`.
2. Confirm the Nexora icon/logo assets and brand styles exist in the remote branch.
3. Confirm the Neon schema and synthetic demo data were initialized and quality checks passed.
4. Confirm Render `/api/health` returns HTTP 200.
5. Verify sign-in and permissions for roles, all business modules, forecasting, campaign estimates, reports/downloads, scenarios, Copilot, administration, and audit behavior.
6. Never claim deployment succeeded solely because a build succeeded; verify the public frontend, backend, and database together.
