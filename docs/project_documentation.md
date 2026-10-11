# SMARTBIZ 360 — MBA Project Documentation

## Abstract

SMARTBIZ 360 integrates descriptive business intelligence, predictive analytics, scenario analysis and a grounded assistant for a synthetic Indian retail and e-commerce enterprise. Thirty months of related enterprise records support a management workflow from identifying a condition through examining evidence, estimating an intervention and exporting a report. The project emphasizes reproducibility, explicit metric definitions, access control and honest uncertainty rather than unsupported business claims.

## Introduction

Retail management must connect sales, finance, customers, employees, marketing and supply-chain performance. Separate spreadsheets make comparisons slow and inconsistent. Nexora Retail & E-Commerce Pvt. Ltd. is the synthetic organization used to demonstrate an integrated decision-support platform. The system is built for an MBA/final-year presentation and is not a deployed commercial ERP.

## Problem Statement

Managers lack a shared, traceable view of profitability and operational risks when department data uses inconsistent dates, definitions and identifiers. A dashboard alone does not explain how to inspect the underlying records or assess a proposed decision. The project addresses that gap with linked data, transparent calculations and an integrated investigation workflow.

## Objectives

Provide reconciled enterprise metrics; support department drill-down; identify customer and operational risk; estimate future revenue and demand; compare conditional business scenarios; answer supported natural-language questions using evidence; generate management reports; and enforce accountable access through authentication, roles and audit logs.

## Scope

The implementation includes twelve analytical business modules, an executive dashboard, six ML pipelines, six scenario types, a business copilot, nine report types and administration. It covers January 2024 through June 2026. External ERP ingestion, statutory accounting, autonomous employment decisions, legal advice and real-world performance guarantees are outside scope.

## Existing System

The comparison baseline is a typical fragmented spreadsheet/reporting workflow, not a measured study of a named company. Such workflows often duplicate data, apply inconsistent KPI definitions and require manual report preparation. This project does not claim quantified productivity gains over a real incumbent system.

## Proposed System

A React interface presents role-specific workspaces backed by FastAPI services and PostgreSQL. SQLAlchemy provides typed relational access. Shared analytical services feed dashboards, reports, simulations and Copilot evidence, reducing formula drift. Predictive artifacts include methodology and validation metadata. Management remains responsible for decisions.

## Methodology

Development proceeded through requirements, relational design, deterministic generation, data-quality validation, analytical services, frontend workspaces, temporal ML evaluation, scenario calculations, reporting and security tests. Seed 360 makes generation repeatable. Tests compare aggregates with source facts and exercise valid/invalid requests, permissions, empty periods and database failures. Browser and container validation are recorded separately when blocked.

## System Architecture

Presentation: React/TypeScript, Recharts and responsive CSS. API: FastAPI routing, Pydantic validation, JWT authentication and role checks. Domain: Pandas analytics, scenario engine, deterministic Copilot and reporting services. Persistence: PostgreSQL, SQLAlchemy and Alembic. ML: scikit-learn/joblib. Container topology: unprivileged Nginx → backend → PostgreSQL, with a one-shot initialization service and persistent model/database volumes. Native deployment remains available.

## Functional Requirements

Users can sign in/out and access authorized modules; filter/search/export analytical views; inspect customer segments and risk predictions; record strategic objectives, knowledge and compliance controls; run/save scenarios; ask supported business questions; generate/view/download/trash/restore reports; and, for admins, manage users and view activity/audits. Backend permissions apply independently of sidebar visibility.

## Non-Functional Requirements

Accuracy: reconcile orders, sales, costs and financial events. Reliability: clear loading, error and empty states, safe failures and recoverable report deletion. Security: password hashing, expiring/revocable JWTs, role checks, validation and transactional audit events. Maintainability: shared modules and documented assumptions. Reproducibility: seed/model metadata and isolated tests. Accessibility/responsiveness require both code review and browser verification; no unmeasured latency or accessibility certification is claimed.

## Database Design

Master entities include customers, products/categories, branches, warehouses, suppliers, employees/departments/teams and users/roles. Orders have many order items and linked sales; customers have many orders. Inventory movements join products and warehouses; supplier receipts link purchases and delivery performance. Campaign metrics link marketing spend and attributed orders. Expense/revenue/transaction/budget facts support finance. HR facts include attendance, performance, satisfaction, training and employment dates. Knowledge/compliance/strategy records capture management content. Generated reports store immutable snapshots and export bytes; security events link actors to timestamped actions. Foreign keys, uniqueness, integer monetary facts and quality checks preserve consistency.

## Module Description

Sales: revenue, units, margins and rankings. Customers: RFM, observed CLV and retention. Finance: profit, expenses, budgets and cash flow. HR: headcount, salary, attendance, performance and attrition. Marketing: campaigns, acquisition and contribution returns. Digital: impressions/clicks/traffic/leads/conversions. Operations: inventory and processing capacity. Supply Chain: delivery, quality and supplier scoring. Strategy: SWOT, BCG and balanced scorecard. Leadership: team health and engagement. Knowledge: searchable documents/FAQ/best practices. Compliance: owned records, contracts, dates and risk alerts. Predictive, scenario, copilot, reporting and administration connect those domains.

## Analytics Methodology

Revenue is historical sold quantity times price; COGS uses historical sold unit cost; gross profit subtracts COGS; net profit further subtracts recognized operating expenses. AOV divides revenue by distinct orders. CAC uses attributed first-time customers. Contribution ROI subtracts attributed cost and marketing spend; ROAS uses revenue/spend. Observed CLV is recorded cumulative gross contribution. Period attrition uses exits divided by average boundary headcount. Inventory turnover uses period COGS/average boundary stock value. Supplier scoring weights delivery, quality and lead time. See METRICS.md for exact scope and denominator caveats.

## Machine Learning Methodology

Revenue/demand models use scaled Ridge regression with trend and annual harmonic features. Churn/attrition classifiers use imputation, scaling/one-hot encoding and regularized logistic regression; they do not use Random Forest. Customer clustering uses log-transformed, standardized RFM features with K-Means (four clusters); rule-based RFM business segments are a separate analytical feature. Marketing uses scaled/one-hot Ridge regression. Time-separated evaluation avoids future leakage; forecast holdout is six complete months. Classification uses applicable accuracy, precision, recall, F1 and ROC-AUC; regression uses MAE/RMSE/R² and baseline comparisons. Clustering uses silhouette. Saved artifacts include versions, dates, features, dataset sizes and checksums. Factors indicate associations, not causation.

## Results

The seeded database contains 12,000 orders, 1,200 customers, 120 products and 120 employee records over 30 months. All major modules have database-backed APIs. The previous complete PostgreSQL suite passed 172 tests; three additional productization checks passed after the final-polish changes. The current pass is tracked in PRODUCTIZATION_VALIDATION.md and data/demo-readiness.json; do not reinterpret historical test counts as current browser/container validation. Numerical demonstration results should be read from the live selected period, not memorized as universal company facts.

## Business Benefits

The workflow gives managers a consistent way to move from an aggregate signal to supporting transactions and a documented response. Reusable definitions reduce reconciliation effort. Reports support communication; access and audit controls support accountability. These are design benefits, not experimentally quantified business outcomes.

## Limitations

Synthetic correlations are designed and may not generalize. Attrition labels are sparse; weak recall remains visible. Forecast intervals are approximate and history is short. CLV is an observed proxy; scenarios use assumptions rather than causal experiments. Attribution does not establish incremental marketing impact. Several statutory accounting treatments and real ingestion are absent. No automatic employee/customer eligibility decision is made. Container execution and current browser acceptance depend on host prerequisites and permissions.

## Future Scope

Add consented real-data ingestion, reconciled returns/tax/write-offs, richer cash and balance-sheet facts, robust model calibration and drift monitoring, more outcome labels, CI browser/accessibility tests, document versioning, notification delivery, deployment monitoring, TLS and disaster-recovery drills. Prioritize demonstrated needs over additional dashboard breadth.

## Conclusion

SMARTBIZ 360 demonstrates a coherent management decision-support workflow combining BI, reproducible predictive models, explicit scenario assumptions, grounded assistance and auditable reporting. Its academic contribution is integration with traceable definitions and transparent limitations. Successful automated checks support implementation quality but do not replace real-world validation, human judgment or deployment testing.
