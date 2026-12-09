# Databricks connection setup (first-stage integration)

The Settings page stores one Databricks SQL workspace connection per signed-in SMARTBIZ 360 account. It can verify connectivity, list up to 250 tables in a selected catalog/schema, and preview at most 50 rows from a listed table. These features do **not** switch the dashboard, finance, forecasting, reports, or other business modules to Databricks data yet; those modules still use the included synthetic demo dataset until source-to-module mappings are implemented.

## Required Databricks setup

1. Create a service principal for this app in the customer's Databricks workspace and create an OAuth secret.
2. Grant that service principal only the needed access to the SQL warehouse and the intended catalog/schema. For the current feature, it needs query access to the warehouse and read-only table visibility/SELECT privileges. Do not grant write, DDL, admin, or broad catalog permissions.
3. Copy the workspace HTTPS URL, SQL warehouse HTTP Path, client ID, and OAuth secret into Settings → Databricks workspace. Save, then use Test connection. After the test succeeds, browse tables and preview data.
4. Rotate the secret in Databricks and re-save the new secret whenever the old one is exposed or retired; use Disconnect to remove the encrypted copy from this app.

## Security and cost notes

- Requests require an authenticated SMARTBIZ 360 session. The server selects the stored connection using the signed-in account ID; clients cannot supply another account's connection ID.
- The OAuth secret is encrypted at rest using a key derived from the server-side JWT_SECRET, and it is never returned by the API. Rotating JWT_SECRET will make previously stored secrets unreadable, so affected accounts must reconnect.
- The API has no arbitrary-SQL endpoint. Connection testing runs SELECT 1; table previews use validated catalog/schema/table identifiers and a fixed LIMIT 50.
- This is currently account-scoped, not yet a shared organization/tenant model. For multi-user customer organizations, a workspace/tenant entity and membership model should be added before representing the connector as organization-wide.
- The SMARTBIZ 360 code and connector have no extra paid integration service, but a Databricks SQL warehouse may incur charges in the customer's Databricks account. Verify workspace pricing before testing.
- Use only synthetic or otherwise approved non-sensitive data during testing. A table preview can display real values from the customer's workspace to users permitted by this app and the configured service principal.

## Validation

Run from the repository root after installing the documented Python requirements:

```powershell
python -m pytest tests/test_databricks.py
python -m pytest
```

Render's configured build command runs Alembic migrations as part of `python -m scripts.prepare_demo`, then seeds/validates the demo data and initializes models.