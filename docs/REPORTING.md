# Reporting engine

Nine report types are available in Reports: Executive Monthly, Sales, Financial, HR Analytics, Marketing, Supply Chain, Customer Analytics, Strategic Performance and Predictive Analytics.

## Generation and history

`POST /api/reporting` accepts `report_type`, optional paired `start`/`end`. Blank dates select the latest recorded month. Executive Monthly requires a single month beginning on day 1; a partial final month is allowed within observed history. Dates outside the database range are rejected.

Generation uses the business modules, executive calculations and saved ML registry. No LLM or external API is required. All three exports and the JSON analytical snapshot are committed atomically to PostgreSQL in `generated_reports` (migration 0006). A rendering failure creates no partial history entry. Only the generating account can view, download, trash or restore its reports; existing Reports permissions apply. Audit events record generation, trash and restore.

- `GET /api/reporting`: paginated history (`offset`, `limit`, `deleted`).
- `GET /api/reporting/{id}`: saved preview and snapshot.
- `GET /api/reporting/{id}/download/{pdf|xlsx|csv}`: stored export bytes.
- `DELETE /api/reporting/{id}`: recoverable trash; hidden from active history and downloads.
- `POST /api/reporting/{id}/restore`: restores access.
- `GET /api/reporting/types`: supported catalog.

Old `/api/reports/{format}` exports remain for backward compatibility. The new Reports UI and executive Generate Report action use the new engine.

## Export scope

PDFs contain a cover, reporting period, generation time, executive summary, KPIs, charts, department tables, risks, management recommendations, limitations and numbered footers. Executive PDFs include health scoring and every requested business section. PDF tables are bounded to 10 rows and 6 fields, with a disclosed digest limit; very long cell text is abbreviated. Full analytical output is retained in Excel/CSV. This is analytical output from the established module services, not a raw transaction dump.

Excel workbooks include Summary, Sales, Customers, Finance, HR, Marketing, Inventory, Supply Chain and Forecast; Strategic reports also include Strategy. The selected type determines PDF focus. Other workbook tabs provide cross-business context. Cells preserve numeric types and contain frozen snapshot values, not editable financial models. Worksheets have section headings, formatting, explicit units, frozen panes and data notes.

CSV is UTF-8 with BOM and a normalized schema: report_type, period_start, period_end, section, table, row, field, value. Nested model metadata is JSON within a quoted value cell. This carries heterogeneous report tables in one valid CSV. Null values are empty; numeric zero remains zero. Spreadsheet formula-looking database text is escaped in both CSV and XLSX.

Predictions use the latest saved six-month model snapshot, independent of the selected historical reporting period. Model dates and limitations are retained. Missing models are labelled unavailable, never substituted with invented estimates. Management actions are grounded in detected conditions and are not causal or legal conclusions.

## Operations

Run `python -m alembic -c backend/alembic.ini upgrade head` before serving the new API. Existing ReportLab/openpyxl dependencies provide portable server-side rendering. Generated artifacts are stored in the database, so database backups preserve history; there are no user-controlled filesystem paths. Trash is recoverable and does not free storage. For much larger deployments, move binary payloads to managed object storage and generation to a job worker.

## Validation

Tests cover all 9 types × 3 formats, readable XLSX/CSV, PDF signatures, exact repeat-download bytes, owner isolation, trash/restore, authentication, invalid types/date ranges and formula-looking text handling. Browser checks generated an Executive Monthly Report, viewed it, downloaded all three formats, moved it to trash and restored it. Live exports contained 9 required worksheets, saved model forecasts and footer/page numbers. PDFs were rendered and inspected with PDFium; text was extracted with pypdf. Test artifacts live under data/report-validation.

Validation result (11 October 2026): full PostgreSQL regression suite **153 passed**; reporting-specific suite **16 passed**, covering all **27 type/format combinations**. Frontend **2 tests passed** and TypeScript/Vite build passed. The build retains the existing bundle-size advisory. The live executive PDF was rendered, its forecasts and page footers verified, and layout refined to prevent orphan headings. A final focused executive export test checks the digest column-order refinement.
Final digest refinement: focused PostgreSQL executive export test passed (1 test); live supplier digest verified to lead with supplier name and supplier score.
