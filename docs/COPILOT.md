# Nexora Business Copilot

## Modes and architecture

The sidebar Copilot page (`#/copilot`) calls the authenticated backend service. `analytics/copilot.py` detects a supported intent, resolves the calendar period, retrieves existing business module calculations / persisted ML predictions, constructs structured evidence and produces a deterministic answer. No generated SQL or arbitrary code is executed.

The default **Deterministic Business Analytics Assistant** needs no external API. It returns answer, key metrics, evidence with source labels, suggested investigative actions, explicit period, limitations, dashboard links and supporting rows. Unsupported questions return a capability explanation. It does not provide legal conclusions or make employment decisions.

**Optional LLM-enhanced evidence prioritization** uses OpenAI Responses structured outputs. Set server-only `OPENAI_API_KEY` and `COPILOT_LLM_MODEL` to a model supporting strict JSON schema, restart the API, and explicitly select the optional mode in the chat. The model can reorder validated evidence/action IDs only. It cannot replace numbers, introduce facts, change the answer, run tools or write business records. Questions, conversation history, customer/employee names, entity-level rows and salary records are excluded from the outbound request. The UI discloses transmission of aggregate evidence and investigative actions to OpenAI. `store:false`, a 15-second timeout, strict output validation, and deterministic recovery on errors/refusals/malformed responses are implemented.

Implementation follows [OpenAI structured output documentation](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses). No paid live API call was required for delivery; provider success, invalid responses and timeouts are tested with mocked HTTP responses. Both key and model must be configured; neither is shipped in client code.

## Analytical coverage

- Sales/revenue and product performance: real order-item revenue, units, COGS and gross contribution.
- Finance: exact profit-change bridge = revenue change − COGS change − operating-expense change. Marketing/logistics expense changes and product contribution/mix are supporting views, not additional bridge terms or causal proof. The answer checks whether a claimed decline actually occurred.
- Customers: rank by observed cumulative gross contribution (CLV proxy), with selected-period revenue, frequency, recency and segment.
- Churn/attrition: highest persisted model probabilities with risk bands and associated factors, model version/date/validation metadata. Missing models produce an explicit unavailable answer. Predictions are not recomputed for arbitrary historical dates.
- Marketing: channel contribution ROI aggregates campaign revenue, COGS and spend before dividing; zero spend gives unavailable ROI. Attribution is not incremental lift.
- Digital marketing: traffic, impressions, clicks, leads and funnel metrics.
- HR: headcount, attendance, attrition, performance, training and salary metrics.
- Inventory/operations: lowest-stock positions and operational KPIs.
- Suppliers/logistics: scorecards ranked weakest first; quality, delivery, lead times and logistics costs.
- Strategy: recorded objectives, scorecard and planning assumptions.
- Risk/investigation: six domains with explicit management review rules; no fabricated universal score. Different units do not establish one quantitatively biggest risk.

## Dates and scope

Default is the latest recorded month. Relative dates use the latest recorded sale (currently 30 June 2026), not the wall clock. Supports full month names/abbreviations with optional year, Q1–Q4, last/this quarter, last month, last year, full history/all time, and explicit start/end inputs. Missing comparison history is disclosed. Out-of-history ranges are rejected. Full calendar periods compare with the same number of preceding calendar months; partial ranges compare equal-length preceding days.

Answers are company-wide. Free-text entity names are not filters; the UI states this and links to dashboards for filtering. Follow-ups such as “What about last month?” reuse the prior intent; “why/that/same” can retain its period. This is bounded intent context, not arbitrary conversational reasoning.

## Persistence and API

Migration `0005` adds `copilot_turns` with owner, conversation UUID, question, response snapshot and timestamp. Each response preserves its original dates and model version. History is private; another user receives 404 for a conversation they do not own. Existing copilot role permissions remain unchanged. Questions are 3–1,000 characters; conversations are limited to 50 turns. History lists the latest 30 conversations by default (up to 100).

- `GET /api/copilot/capabilities`
- `POST /api/copilot` with question, optional conversation_id/start/end/use_llm
- `GET /api/copilot/history`
- `GET /api/copilot/history/{conversation_id}`

Run migrations with `python -m alembic -c backend/alembic.ini upgrade head`. Run focused checks with `python -m pytest tests/test_copilot.py -q`. PostgreSQL tests must use an isolated database named `smartbiz_test`; the fixture clears only that test database.
