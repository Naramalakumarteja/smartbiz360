# Frozen revision 0002 schema. Do not edit for subsequent migrations.
"""Enterprise facts, stored in integer paise for exact monetary reconciliation.

Core tables share the ORM metadata and are consumed by the bulk data pipeline.
Nullable source references are intentional; checks enforce valid source shapes.
"""

from sqlalchemy import Table, Column as C, Integer as I, BigInteger as B, String as S
from sqlalchemy import Date as D, Float as F, Boolean as Bool, ForeignKey as FK
from sqlalchemy import CheckConstraint as CK, UniqueConstraint as UQ


def define_enterprise_tables(metadata):
    def pk():
        return C("id", I, primary_key=True)

    def ref(name, target, nullable=False, unique=False):
        return C(
            name, I, FK(target + ".id"), nullable=nullable, unique=unique, index=True
        )

    def col(name, kind, **kw):
        return C(name, kind, nullable=False, **kw)

    def table(name, *columns):
        return Table(name, metadata, pk(), *columns)

    table(
        "teams",
        col("name", S(100)),
        ref("department_id", "departments"),
        ref("branch_id", "branches"),
        ref("leader_id", "employees"),
    )
    table(
        "employee_employment",
        ref("employee_id", "employees", unique=True),
        ref("team_id", "teams"),
        col("hire_date", D),
        C("exit_date", D),
        col("exit_reason", S(80)),
        col("monthly_salary_cents", B),
        CK("exit_date IS NULL OR exit_date >= hire_date"),
        CK("monthly_salary_cents > 0"),
    )
    table(
        "employee_attendance",
        ref("employee_id", "employees"),
        col("date", D, index=True),
        col("status", S(20)),
        col("hours", F),
        col("overtime_hours", F),
        UQ("employee_id", "date"),
        CK("hours >= 0 AND hours <= 12"),
        CK("overtime_hours >= 0 AND overtime_hours <= 6"),
        CK("status IN ('Present','Leave','Absent')"),
    )
    table(
        "employee_performance",
        ref("employee_id", "employees"),
        col("month", D, index=True),
        col("score", F),
        col("goals_completed", I),
        col("goals_assigned", I),
        UQ("employee_id", "month"),
        CK("score BETWEEN 1 AND 5"),
        CK("goals_completed BETWEEN 0 AND goals_assigned"),
    )
    table(
        "employee_satisfaction",
        ref("employee_id", "employees"),
        col("month", D, index=True),
        col("score", F),
        col("workload_score", F),
        UQ("employee_id", "month"),
        CK("score BETWEEN 1 AND 10"),
        CK("workload_score BETWEEN 1 AND 10"),
    )
    table(
        "employee_training",
        ref("employee_id", "employees"),
        col("date", D, index=True),
        col("course", S(100)),
        col("hours", I),
        col("cost_cents", B),
        col("assessment_score", F),
        ref("expense_id", "expenses", unique=True),
        UQ("employee_id", "date", "course"),
        CK("hours > 0 AND cost_cents >= 0"),
    )
    table(
        "payroll",
        ref("employee_id", "employees"),
        col("month", D, index=True),
        col("paid_days", I),
        col("gross_cents", B),
        ref("expense_id", "expenses", unique=True),
        UQ("employee_id", "month"),
        CK("paid_days BETWEEN 1 AND 31"),
        CK("gross_cents > 0"),
    )
    table(
        "team_performance",
        ref("team_id", "teams"),
        col("month", D, index=True),
        col("active_members", I),
        col("average_score", F),
        col("average_satisfaction", F),
        UQ("team_id", "month"),
        CK("active_members > 0"),
    )
    table(
        "campaign_periods",
        ref("campaign_id", "marketing_campaigns", unique=True),
        col("start_date", D),
        col("end_date", D),
        ref("expense_id", "expenses", unique=True),
        CK("end_date >= start_date"),
    )
    table(
        "sales",
        ref("order_id", "orders", unique=True),
        col("date", D, index=True),
        col("total_cents", B),
        col("cost_cents", B),
        ref("campaign_id", "marketing_campaigns", nullable=True),
        CK("total_cents >= 0 AND cost_cents >= 0"),
    )
    table(
        "revenues",
        ref("sale_id", "sales", unique=True),
        col("date", D, index=True),
        col("amount_cents", B),
        CK("amount_cents >= 0"),
    )
    table(
        "purchase_receipts",
        ref("supplier_id", "suppliers"),
        ref("product_id", "products"),
        ref("warehouse_id", "warehouses"),
        col("ordered_date", D),
        col("promised_date", D),
        col("received_date", D, index=True),
        col("quantity", I),
        col("unit_cost_cents", B),
        col("on_time", Bool),
        col("defect_units", I),
        CK("ordered_date <= promised_date AND promised_date <= received_date"),
        CK("quantity > 0 AND unit_cost_cents > 0"),
        CK("defect_units BETWEEN 0 AND quantity"),
    )
    table(
        "inventory_movements",
        ref("product_id", "products"),
        ref("warehouse_id", "warehouses"),
        col("date", D, index=True),
        col("kind", S(20)),
        col("quantity_delta", I),
        col("unit_cost_cents", B),
        ref("order_item_id", "order_items", nullable=True, unique=True),
        ref("receipt_id", "purchase_receipts", nullable=True, unique=True),
        CK(
            "(kind='opening' AND quantity_delta>=0 AND order_item_id IS NULL AND receipt_id IS NULL) OR "
            "(kind='receipt' AND quantity_delta>0 AND receipt_id IS NOT NULL AND order_item_id IS NULL) OR "
            "(kind='sale' AND quantity_delta<0 AND order_item_id IS NOT NULL AND receipt_id IS NULL)"
        ),
    )
    table(
        "inventory_snapshots",
        ref("product_id", "products"),
        ref("warehouse_id", "warehouses"),
        col("month", D, index=True),
        col("stock", I),
        col("value_cents", B),
        UQ("product_id", "warehouse_id", "month"),
        CK("stock >= 0 AND value_cents >= 0"),
    )
    table(
        "supplier_performance",
        ref("supplier_id", "suppliers"),
        col("month", D, index=True),
        col("deliveries", I),
        col("on_time_deliveries", I),
        col("received_units", I),
        col("defect_units", I),
        col("average_lead_days", F),
        UQ("supplier_id", "month"),
        CK("on_time_deliveries BETWEEN 0 AND deliveries"),
        CK("defect_units BETWEEN 0 AND received_units"),
    )
    table(
        "logistics",
        ref("shipment_id", "shipments", unique=True),
        ref("warehouse_id", "warehouses"),
        col("dispatch_date", D),
        col("promised_date", D),
        col("delivery_date", D),
        col("distance_km", I),
        col("carrier", S(80)),
        col("cost_cents", B),
        ref("expense_id", "expenses", unique=True),
        CK("dispatch_date <= promised_date AND dispatch_date <= delivery_date"),
        CK("distance_km > 0 AND cost_cents > 0"),
    )
    table(
        "digital_campaign_metrics",
        ref("campaign_id", "marketing_campaigns"),
        col("date", D, index=True),
        col("impressions", I),
        col("clicks", I),
        col("conversions", I),
        col("spend_cents", B),
        col("revenue_cents", B),
        UQ("campaign_id", "date"),
        CK("impressions >= clicks AND clicks >= conversions AND conversions >= 0"),
        CK("spend_cents >= 0 AND revenue_cents >= 0"),
    )
    table(
        "website_metrics",
        col("date", D, unique=True, index=True),
        col("sessions", I),
        col("pageviews", I),
        col("bounced_sessions", I),
        col("orders", I),
        col("revenue_cents", B),
        CK("pageviews >= sessions AND sessions >= orders"),
        CK("bounced_sessions BETWEEN 0 AND sessions"),
    )
    table(
        "financial_transactions",
        col("date", D, index=True),
        col("kind", S(30)),
        col("amount_cents", B),
        ref("revenue_id", "revenues", nullable=True, unique=True),
        ref("expense_id", "expenses", nullable=True, unique=True),
        ref("receipt_id", "purchase_receipts", nullable=True, unique=True),
        CK(
            "(kind='customer_receipt' AND amount_cents>=0 AND revenue_id IS NOT NULL AND expense_id IS NULL AND receipt_id IS NULL) OR "
            "(kind='expense_payment' AND amount_cents<=0 AND expense_id IS NOT NULL AND revenue_id IS NULL AND receipt_id IS NULL) OR "
            "(kind='supplier_payment' AND amount_cents<=0 AND receipt_id IS NOT NULL AND revenue_id IS NULL AND expense_id IS NULL) OR "
            "(kind='opening_cash' AND amount_cents>0 AND revenue_id IS NULL AND expense_id IS NULL AND receipt_id IS NULL)"
        ),
    )
    table(
        "budgets",
        ref("department_id", "departments"),
        col("month", D, index=True),
        col("category", S(40)),
        col("amount_cents", B),
        UQ("department_id", "month", "category"),
        CK("amount_cents >= 0"),
    )
    table(
        "contracts",
        ref("supplier_id", "suppliers"),
        col("title", S(150)),
        col("start_date", D),
        col("end_date", D),
        col("value_cents", B),
        col("payment_terms_days", I),
        ref("compliance_id", "compliance_records"),
        UQ("supplier_id", "start_date"),
        CK("end_date > start_date"),
        CK("value_cents > 0"),
    )
    table(
        "seed_runs",
        col("version", S(40)),
        col("seed", I),
        col("start_date", D),
        col("end_date", D),
        col("fingerprint", S(64)),
        col("row_count", I),
        UQ("version", "seed"),
    )
