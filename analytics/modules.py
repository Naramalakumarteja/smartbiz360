"""Business module calculations over persisted facts. No display-only KPI constants."""

from datetime import date, timedelta
import math
import pandas as pd
from sqlalchemy import select
from backend.app.db import Base
from analytics.enterprise import rfm, campaign_roi, cash_flow
from database.generate import START, END

MODULES = [
    "sales",
    "customers",
    "finance",
    "hr",
    "marketing",
    "digital-marketing",
    "operations",
    "supply-chain",
    "strategy",
    "leadership",
    "knowledge",
    "compliance",
]


def ratio(a, b, scale=100):
    return round(float(a) / float(b) * scale, 2) if b else None


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, (date, pd.Timestamp)):
        return value.isoformat()[:10]
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float):
        return round(value, 2) if math.isfinite(value) else None
    return value


def rows(frame):
    return clean(frame.to_dict("records"))


def kpi(label, value, format="number", note=""):
    return {"label": label, "value": clean(value), "format": format, "note": note}


def chart(title, frame, x, series, kind="bar"):
    return {
        "title": title,
        "data": rows(frame) if isinstance(frame, pd.DataFrame) else frame,
        "x": x,
        "series": series,
        "kind": kind,
    }


def table(title, frame):
    return {
        "title": title,
        "rows": rows(frame) if isinstance(frame, pd.DataFrame) else clean(frame),
    }


def between(frame, start, end, column="date"):
    if frame.empty:
        return frame.copy()
    values = pd.to_datetime(frame[column])
    return frame[(values >= pd.Timestamp(start)) & (values <= pd.Timestamp(end))].copy()


def grouped(frame, key, values):
    return (
        frame.groupby(key, dropna=False)[values].sum().reset_index()
        if not frame.empty
        else pd.DataFrame(columns=[key, *values])
    )


class Facts:
    def __init__(
        self, db, start, end, branch=None, department=None, category=None, channel=None
    ):
        self.db = db
        self.start = start or START
        self.end = end or END
        self.branch = branch
        self.department = department
        self.category = category
        self.channel = channel
        self.cache = {}

    def f(self, name):
        if name not in self.cache:
            self.cache[name] = pd.read_sql(
                select(Base.metadata.tables[name]), self.db.connection()
            )
        return self.cache[name].copy()

    def period(self, name, column="date"):
        return between(self.f(name), self.start, self.end, column)

    def sales(self, start=None, end=None):
        items = self.f("order_items").rename(columns={"id": "item_id"})
        orders = self.f("orders").rename(columns={"id": "order_id"})
        f = items.merge(orders, on="order_id")
        products = self.f("products").set_index("id")
        categories = self.f("categories").set_index("id")
        branches = self.f("branches").set_index("id")
        f["product"] = f.product_id.map(products.name)
        f["category_id"] = f.product_id.map(products.category_id)
        f["category"] = f.category_id.map(categories.name)
        f["branch"] = f.branch_id.map(branches.name)
        f["revenue"] = f.quantity * f.unit_price
        f["cost"] = f.quantity * f.unit_cost
        f["profit"] = f.revenue - f.cost
        f["month"] = pd.to_datetime(f.date).dt.strftime("%Y-%m")
        f = between(f, start or self.start, end or self.end)
        if self.branch:
            f = f[f.branch_id == self.branch]
        if self.category:
            f = f[f.category_id == self.category]
        if self.channel:
            f = f[f.channel == self.channel]
        return f

    def employees(self):
        f = self.f("employees").merge(
            self.f("employee_employment").drop(columns="id"),
            left_on="id",
            right_on="employee_id",
        )
        f["department"] = f.department_id.map(
            self.f("departments").set_index("id").name
        )
        if self.department:
            f = f[f.department_id == self.department]
        if self.branch:
            f = f[f.branch_id == self.branch]
        return f

    def result(self, module, kpis, charts, tables, notes, filters=None):
        options = {}
        for key in filters or []:
            if key in ["branch", "department", "category"]:
                name = {
                    "branch": "branches",
                    "department": "departments",
                    "category": "categories",
                }[key]
                options[key] = [
                    {"value": int(r.id), "label": r["name"]}
                    for _, r in self.f(name).iterrows()
                ]
            elif key == "channel":
                options[key] = [
                    {"value": v, "label": v}
                    for v in ["Online", "Retail", "Marketplace"]
                ]
        return clean(
            {
                "module": module,
                "period": {"start": self.start, "end": self.end},
                "kpis": kpis,
                "charts": charts,
                "tables": tables,
                "notes": notes,
                "filters": options,
            }
        )


def sales_module(f):
    s = f.sales()
    monthly = grouped(s, "month", ["revenue", "cost", "profit"])
    products = grouped(
        s, "product", ["revenue", "cost", "profit", "quantity"]
    ).sort_values("revenue", ascending=False)
    growth = (
        ratio(
            monthly.iloc[-1].revenue - monthly.iloc[-2].revenue,
            monthly.iloc[-2].revenue,
        )
        if len(monthly) > 1
        else None
    )
    orders = s.order_id.nunique()
    revenue = s.revenue.sum()
    gross = s.profit.sum()
    return f.result(
        "sales",
        [
            kpi("Revenue", revenue, "money"),
            kpi("Orders", orders),
            kpi("Units sold", s.quantity.sum()),
            kpi("Average order value", ratio(revenue, orders, 1), "money"),
            kpi(
                "Latest month growth",
                growth,
                "percent",
                "Latest observed month vs previous observed month; partial months are not normalized.",
            ),
            kpi("Gross margin", ratio(gross, revenue), "percent"),
        ],
        [
            chart(
                "Revenue and product cost",
                monthly,
                "month",
                ["revenue", "cost"],
                "line",
            ),
            chart("Monthly sales", monthly, "month", ["revenue"]),
            chart(
                "Category performance",
                grouped(s, "category", ["revenue", "profit"]),
                "category",
                ["revenue", "profit"],
            ),
            chart(
                "Branch performance",
                grouped(s, "branch", ["revenue"]),
                "branch",
                ["revenue"],
            ),
            chart(
                "Sales channels",
                grouped(s, "channel", ["revenue"]),
                "channel",
                ["revenue"],
                "pie",
            ),
            chart("Top products", products.head(10), "product", ["revenue"]),
            chart(
                "Lowest-profit products",
                products.sort_values("profit").head(10),
                "product",
                ["profit"],
            ),
        ],
        [
            table("Product performance", products),
            table(
                "Orders",
                s.groupby(["order_id", "date", "customer_id", "branch", "channel"])
                .agg(revenue=("revenue", "sum"), units=("quantity", "sum"))
                .reset_index(),
            ),
        ],
        [
            "All values use selected dates and dimensions. Revenue excludes tax; gross margin subtracts historical line-item cost."
        ],
        ["branch", "category", "channel"],
    )


def customer_module(f):
    result = pd.DataFrame(
        rfm(f.db, f.start, f.end),
        columns=[
            "customer_id",
            "customer",
            "recency_days",
            "frequency",
            "monetary_value",
        ],
    )
    profiles = f.f("customers").rename(columns={"id": "customer_id"})
    result = result.merge(profiles[["customer_id", "joined"]], on="customer_id")

    def segment(r):
        if r.frequency == 0:
            return "Lost Customers"
        recency = r.recency_days
        if recency > 180:
            return "Lost Customers"
        if recency > 90:
            return "At Risk"
        if (f.end - r.joined).days <= 90:
            return "New Customers"
        if recency <= 60 and r.frequency >= 10:
            return "Champions"
        if r.frequency >= 5:
            return "Loyal"
        return "Potential Loyalists"

    result["segment"] = (
        result.apply(segment, axis=1) if len(result) else pd.Series(dtype=str)
    )
    allsales = f.sales(START, f.end)
    profit = allsales.groupby("customer_id").profit.sum()
    result["observed_clv"] = result.customer_id.map(profit).fillna(0)
    result["average_order_value"] = result.apply(
        lambda r: ratio(r.monetary_value, r.frequency, 1), axis=1
    )
    result["churn_indicator"] = result.segment.isin(["At Risk", "Lost Customers"]).map(
        {True: "Inactive >90 days or no purchases", False: "Recent purchase"}
    )
    recent = f.sales(f.end - timedelta(days=89), f.end)
    prior = f.sales(f.end - timedelta(days=179), f.end - timedelta(days=90))
    a = set(prior.customer_id)
    b = set(recent.customer_id)
    distribution = (
        result.groupby("segment")
        .agg(customers=("customer_id", "count"), revenue=("monetary_value", "sum"))
        .reset_index()
    )
    trend = (
        allsales.groupby("month")
        .agg(
            purchasing_customers=("customer_id", "nunique"),
            orders=("order_id", "nunique"),
        )
        .reset_index()
    )
    retention = ratio(len(a & b), len(a))
    return f.result(
        "customers",
        [
            kpi("Customer profiles", len(result)),
            kpi("Purchasing customers", sum(result.frequency > 0)),
            kpi(
                "Observed CLV",
                result.observed_clv.mean() if len(result) else None,
                "money",
                "Mean cumulative gross contribution through the selected end date; not predicted lifetime value.",
            ),
            kpi(
                "90-day retention",
                retention,
                "percent",
                "Previous 90-day purchasing cohort returning in the latest 90 days.",
            ),
            kpi(
                "Churn indicators",
                sum(result.segment.isin(["At Risk", "Lost Customers"])),
            ),
            kpi(
                "Repeat-purchase rate",
                ratio(sum(result.frequency > 1), sum(result.frequency > 0)),
                "percent",
            ),
        ],
        [
            chart("Customer segments", distribution, "segment", ["customers"], "pie"),
            chart("Segment revenue", distribution, "segment", ["revenue"]),
            chart(
                "Purchase behavior",
                trend,
                "month",
                ["purchasing_customers", "orders"],
                "line",
            ),
        ],
        [
            table(
                "Customer profiles and RFM",
                result.sort_values("monetary_value", ascending=False),
            )
        ],
        [
            "Segmentation uses selected-period frequency and recency at the selected end date. Inactivity is an indicator, not a confirmed churn event.",
            "Observed CLV uses all available historical gross contribution; no unsupported lifetime forecast is made.",
        ],
    )


def finance_module(f):
    s = f.sales()
    expenses = f.period("expenses")
    expenses["month"] = pd.to_datetime(expenses.date).dt.strftime("%Y-%m")
    monthly = (
        grouped(s, "month", ["revenue", "cost"])
        .merge(grouped(expenses, "month", ["amount"]), on="month", how="outer")
        .fillna(0)
        .rename(columns={"amount": "expenses"})
        .sort_values("month")
    )
    monthly["net_profit"] = monthly.revenue - monthly.cost - monthly.expenses
    revenue = s.revenue.sum()
    cost = s.cost.sum()
    opex = expenses.amount.sum()
    profit = revenue - cost - opex
    budgets = f.period("budgets", "month")
    budgets["month_label"] = pd.to_datetime(budgets.month).dt.strftime("%Y-%m")
    budgets["budget"] = budgets.amount_cents / 100
    budget = (
        budgets.groupby("category")
        .budget.sum()
        .reset_index()
        .merge(
            expenses.groupby("category")
            .amount.sum()
            .reset_index()
            .rename(columns={"amount": "actual"}),
            on="category",
            how="outer",
        )
        .fillna(0)
    )
    budget["variance"] = budget.budget - budget.actual
    cash = pd.DataFrame(
        cash_flow(f.db, f.start, f.end),
        columns=[
            "month",
            "opening_cash",
            "cash_inflow",
            "cash_outflow",
            "net_cash_flow",
            "closing_cash",
        ],
    )
    pnl = pd.DataFrame(
        [
            {"line": n, "amount": v}
            for n, v in [
                ("Revenue", revenue),
                ("Product cost", -cost),
                ("Gross profit", revenue - cost),
                ("Operating expenses", -opex),
                ("Net profit", profit),
            ]
        ]
    )
    ratios = [
        {"ratio": "Gross margin %", "value": ratio(revenue - cost, revenue)},
        {"ratio": "Net margin %", "value": ratio(profit, revenue)},
        {"ratio": "Operating expense / revenue %", "value": ratio(opex, revenue)},
        {
            "ratio": "Operating cash / net profit",
            "value": ratio(cash.net_cash_flow.sum(), profit, 1) if len(cash) else None,
        },
    ]
    return f.result(
        "finance",
        [
            kpi("Revenue", revenue, "money"),
            kpi("Operating expenses", opex, "money"),
            kpi("Gross profit", revenue - cost, "money"),
            kpi("Net profit", profit, "money"),
            kpi("Profit margin", ratio(profit, revenue), "percent"),
            kpi(
                "Operating cash flow",
                cash.net_cash_flow.sum() if len(cash) else 0,
                "money",
            ),
            kpi(
                "Budget variance",
                budget.variance.sum(),
                "money",
                "Budget minus actual; positive is under budget.",
            ),
        ],
        [
            chart("Profit and loss", pnl, "line", ["amount"]),
            chart(
                "Profitability trend",
                monthly,
                "month",
                ["revenue", "expenses", "net_profit"],
                "line",
            ),
            chart(
                "Expense breakdown",
                grouped(expenses, "category", ["amount"]),
                "category",
                ["amount"],
                "pie",
            ),
            chart(
                "Cash-flow trend",
                cash,
                "month",
                ["cash_inflow", "cash_outflow", "net_cash_flow"],
                "line",
            ),
            chart("Budget versus actual", budget, "category", ["budget", "actual"]),
        ],
        [
            table("Monthly P&L", monthly),
            table("Budget variance", budget),
            table("Financial ratios", ratios),
            table("Cash settlements by month", cash),
        ],
        [
            "Pre-tax management P&L. Product purchases are capitalized into stock and expensed through cost of goods sold; cash settlements are separate.",
            "Ratios requiring unmodeled debt, tax or fixed assets are not fabricated.",
        ],
    )


def hr_module(f):
    e = f.employees()
    asof = pd.Timestamp(f.end)
    hire = pd.to_datetime(e.hire_date)
    exit_ = pd.to_datetime(e.exit_date)
    active = e[(hire <= asof) & (exit_.isna() | (exit_ > asof))]
    opening = e[
        (hire <= pd.Timestamp(f.start))
        & (exit_.isna() | (exit_ >= pd.Timestamp(f.start)))
    ]
    left = e[(exit_ >= pd.Timestamp(f.start)) & (exit_ <= asof)]
    ids = set(e.id)
    attendance = f.period("employee_attendance")
    attendance = attendance[attendance.employee_id.isin(ids)]
    performance = f.period("employee_performance", "month")
    performance = performance[performance.employee_id.isin(ids)]
    training = f.period("training_assignments", "due_date")
    training = training[training.employee_id.isin(ids)]
    satisfaction = f.period("employee_satisfaction", "month")
    satisfaction = satisfaction[satisfaction.employee_id.isin(ids)]
    departments = (
        active.groupby("department")
        .agg(headcount=("id", "count"), average_salary=("salary", "mean"))
        .reset_index()
    )
    attendance["month"] = pd.to_datetime(attendance.date).dt.strftime("%Y-%m")
    attendance["present"] = (attendance.status == "Present").astype(int)
    trend = (
        attendance.groupby("month")
        .agg(
            scheduled_days=("id", "count"),
            present_days=("present", "sum"),
            overtime_hours=("overtime_hours", "sum"),
        )
        .reset_index()
    )
    trend["attendance_percent"] = trend.apply(
        lambda r: ratio(r.present_days, r.scheduled_days), axis=1
    )
    performance["department"] = performance.employee_id.map(
        e.set_index("id").department
    )
    scores = performance.groupby("department").score.mean().reset_index()
    completion = ratio(sum(training.status == "Completed"), len(training))
    return f.result(
        "hr",
        [
            kpi("Headcount", len(active), "number", "Active at selected end date."),
            kpi(
                "Attrition rate",
                ratio(len(left), (len(opening) + len(active)) / 2),
                "percent",
                "Departures / average opening and closing headcount; not annualized.",
            ),
            kpi(
                "Average salary", active.salary.mean() if len(active) else None, "money"
            ),
            kpi(
                "Attendance",
                ratio(sum(attendance.status == "Present"), len(attendance)),
                "percent",
            ),
            kpi(
                "Average performance",
                performance.score.mean() if len(performance) else None,
                "number",
                "Scale 1–5.",
            ),
            kpi("Training completion", completion, "percent"),
            kpi(
                "Satisfaction",
                satisfaction.score.mean() if len(satisfaction) else None,
                "number",
                "Scale 1–10.",
            ),
        ],
        [
            chart("Department headcount", departments, "department", ["headcount"]),
            chart(
                "Salary by department", departments, "department", ["average_salary"]
            ),
            chart("Attendance trend", trend, "month", ["attendance_percent"], "line"),
            chart("Performance by department", scores, "department", ["score"]),
        ],
        [
            table(
                "Employee directory",
                e[
                    [
                        "id",
                        "name",
                        "department",
                        "salary",
                        "hire_date",
                        "exit_date",
                        "satisfaction",
                        "overtime",
                    ]
                ],
            ),
            table("Attendance by month", trend),
            table("Training assignments", training),
        ],
        [
            "Attendance measures scheduled weekdays. Training completion uses persisted assignments, including outstanding courses."
        ],
        ["branch", "department"],
    )


def marketing_module(f, digital=False):
    campaigns = pd.DataFrame(
        campaign_roi(f.db, f.start, f.end),
        columns=[
            "campaign_id",
            "campaign",
            "channel",
            "spend",
            "attributed_revenue",
            "attributed_cost",
            "conversions",
            "roas",
            "contribution_roi_percent",
        ],
    )
    metrics = f.period("digital_campaign_metrics")
    metrics = metrics.merge(
        f.f("campaign_leads").drop(columns="id"),
        left_on="id",
        right_on="metric_id",
        how="left",
    )
    metrics["leads"] = metrics.leads.fillna(0)
    metrics["channel"] = metrics.campaign_id.map(
        f.f("marketing_campaigns").set_index("id").channel
    )
    metrics["month"] = pd.to_datetime(metrics.date).dt.strftime("%Y-%m")
    sales = f.f("sales").merge(
        f.f("orders")[["id", "customer_id", "date"]].rename(
            columns={"id": "order_id", "date": "order_date"}
        ),
        on="order_id",
    )
    first = sales.sort_values(["date", "order_id"]).drop_duplicates("customer_id")
    new = between(first, f.start, f.end)
    acquired = new[new.campaign_id.notna()].customer_id.nunique()
    spend = metrics.spend_cents.sum() / 100
    revenue = metrics.revenue_cents.sum() / 100
    conversions = metrics.conversions.sum()
    clicks = metrics.clicks.sum()
    impressions = metrics.impressions.sum()
    leads = metrics.leads.sum()
    cost = campaigns.attributed_cost.sum() if len(campaigns) else 0
    totals = grouped(
        metrics,
        "channel",
        [
            "impressions",
            "clicks",
            "leads",
            "conversions",
            "spend_cents",
            "revenue_cents",
        ],
    )
    totals["spend"] = totals.spend_cents / 100
    totals["revenue"] = totals.revenue_cents / 100
    trend = grouped(metrics, "month", ["impressions", "clicks", "leads", "conversions"])
    website = f.period("website_metrics")
    website["month"] = pd.to_datetime(website.date).dt.strftime("%Y-%m")
    traffic = grouped(website, "month", ["sessions", "pageviews", "orders"])
    funnel = [
        {"stage": n, "count": v}
        for n, v in [
            ("Impressions", impressions),
            ("Clicks", clicks),
            ("Leads", leads),
            ("Conversions", conversions),
        ]
    ]
    if digital:
        kpis = [
            kpi("Impressions", impressions),
            kpi("Clicks", clicks),
            kpi("CTR", ratio(clicks, impressions), "percent"),
            kpi("Website sessions", website.sessions.sum()),
            kpi("Leads", leads),
            kpi("Conversions", conversions),
            kpi("Click conversion rate", ratio(conversions, clicks), "percent"),
        ]
    else:
        kpis = [
            kpi("Campaigns", len(campaigns)),
            kpi("Spend", spend, "money"),
            kpi("Leads", leads),
            kpi("Conversions", conversions),
            kpi("Attributed revenue", revenue, "money"),
            kpi(
                "CAC",
                ratio(spend, acquired, 1),
                "money",
                "Spend / first-time customers whose first order has campaign attribution.",
            ),
            kpi("Contribution ROI", ratio(revenue - cost - spend, spend), "percent"),
            kpi("ROAS", ratio(revenue, spend, 1), "number", "Revenue / spend."),
        ]
    return f.result(
        "digital-marketing" if digital else "marketing",
        kpis,
        [
            chart("Acquisition funnel", funnel, "stage", ["count"], "funnel"),
            chart("Channel performance", totals, "channel", ["conversions", "leads"]),
            chart(
                "Campaign contribution",
                campaigns.head(20),
                "campaign",
                ["contribution_roi_percent"],
            ),
            chart(
                "Digital trend",
                trend,
                "month",
                ["clicks", "leads", "conversions"],
                "line",
            ),
            chart(
                "Website traffic", traffic, "month", ["sessions", "pageviews"], "line"
            ),
        ],
        [
            table("Campaign performance", campaigns),
            table("Channel performance", totals),
            table(
                "Daily digital metrics",
                metrics[
                    [
                        "date",
                        "campaign_id",
                        "channel",
                        "impressions",
                        "clicks",
                        "leads",
                        "conversions",
                    ]
                ],
            ),
            table("Website metrics", website),
        ],
        [
            "Leads are explicit synthetic captured-lead facts. Conversion counts are attributed orders, not unique customers. Website traffic covers Online only; campaign traffic can include marketplaces.",
            "Contribution ROI deducts attributed product cost and spend; ROAS does not. Attribution is observational, not causal incrementality.",
        ],
    )


def operations_module(f):
    s = f.sales()
    orders = s[["order_id", "date", "month", "branch_id", "branch"]].drop_duplicates()
    warehouse = f.f("warehouses")
    assumptions = f.f("business_assumptions").set_index("name").value
    branches = f.f("branches")
    period_days = (f.end - f.start).days + 1
    capacity = pd.DataFrame(
        [
            {
                "branch_id": int(b.id),
                "branch": b["name"],
                "capacity": float(assumptions.get(f"warehouse_capacity_{b.id}", 0))
                * period_days,
            }
            for _, b in branches.iterrows()
        ]
    )
    capacity = capacity.merge(
        orders.groupby("branch_id").size().rename("orders"), on="branch_id", how="left"
    ).fillna(0)
    if f.branch:
        capacity = capacity[capacity.branch_id == f.branch]
    capacity["utilization_percent"] = capacity.apply(
        lambda r: ratio(r.orders, r.capacity), axis=1
    )
    shipments = f.f("shipments").merge(
        f.f("logistics").drop(columns="id"), left_on="id", right_on="shipment_id"
    )
    shipped = shipments[
        shipments.order_id.isin(orders.order_id)
        & (pd.to_datetime(shipments.delivery_date) <= pd.Timestamp(f.end))
    ]
    raw_orders = f.f("orders")
    online = raw_orders[
        raw_orders.id.isin(orders.order_id) & (raw_orders.channel != "Retail")
    ]
    movements = f.f("inventory_movements")
    movements = movements[pd.to_datetime(movements.date) <= pd.Timestamp(f.end)]
    if f.branch:
        movements = movements[movements.warehouse_id == f.branch]
    stock = (
        movements.groupby(["product_id", "warehouse_id"])
        .quantity_delta.sum()
        .reset_index()
        .rename(columns={"quantity_delta": "stock"})
    )
    products = f.f("products").set_index("id")
    stock["product"] = stock.product_id.map(products.name)
    stock["value"] = stock.stock * stock.product_id.map(products.cost)
    stock["reorder_status"] = stock.stock.map(
        lambda x: "Below reorder level" if x < 12 else "Available"
    )
    demand = orders.groupby("month").size().rename("orders").reset_index()
    invtrend = f.period("inventory_snapshots", "month")
    invtrend["month"] = pd.to_datetime(invtrend.month).dt.strftime("%Y-%m")
    if f.branch:
        invtrend = invtrend[invtrend.warehouse_id == f.branch]
    invtrend = grouped(invtrend, "month", ["value_cents"])
    invtrend["inventory_value"] = invtrend.value_cents / 100
    return f.result(
        "operations",
        [
            kpi(
                "Orders processed",
                len(orders),
                "number",
                "Orders are the processing throughput proxy.",
            ),
            kpi("Configured capacity", capacity.capacity.sum()),
            kpi(
                "Capacity utilization",
                ratio(len(orders), capacity.capacity.sum()),
                "percent",
            ),
            kpi("Units demanded", s.quantity.sum()),
            kpi(
                "Fulfillment rate",
                ratio(len(shipped), len(online)),
                "percent",
                "Delivered non-retail orders by selected end / non-retail orders placed in the window.",
            ),
            kpi("Inventory value", stock.value.sum(), "money"),
            kpi("Low-stock positions", sum(stock.stock < 12)),
            kpi(
                "Delivery cycle",
                shipped.delivery_days.mean() if len(shipped) else None,
                "number",
                "Mean calendar days; not factory production time.",
            ),
        ],
        [
            chart("Demand trend", demand, "month", ["orders"], "line"),
            chart(
                "Capacity versus throughput", capacity, "branch", ["capacity", "orders"]
            ),
            chart("Utilization", capacity, "branch", ["utilization_percent"]),
            chart(
                "Inventory value trend", invtrend, "month", ["inventory_value"], "line"
            ),
        ],
        [
            table("Branch capacity", capacity),
            table("Inventory positions", stock),
            table("Order processing", orders),
        ],
        [
            "Capacity is a persisted management planning assumption. This retailer processes orders; no fabricated manufacturing production is shown. Inventory is reconstructed as of the selected end date."
        ],
        ["branch"],
    )


def supply_module(f):
    receipts = f.period("purchase_receipts", "received_date")
    suppliers = f.f("suppliers").set_index("id")
    receipts["lead_days"] = (
        pd.to_datetime(receipts.received_date) - pd.to_datetime(receipts.ordered_date)
    ).dt.days
    score = (
        receipts.groupby("supplier_id")
        .agg(
            deliveries=("id", "count"),
            on_time=("on_time", "sum"),
            units=("quantity", "sum"),
            defects=("defect_units", "sum"),
            lead_days=("lead_days", "mean"),
        )
        .reset_index()
    )
    score["supplier"] = score.supplier_id.map(suppliers.name)
    score["on_time_percent"] = score.apply(
        lambda r: ratio(r.on_time, r.deliveries), axis=1
    )
    score["quality_percent"] = score.apply(
        lambda r: ratio(r.units - r.defects, r.units), axis=1
    )
    score["supplier_score"] = (
        0.6 * score.on_time_percent
        + 0.25 * score.quality_percent
        + 0.15 * (100 - 5 * (score.lead_days - 5).clip(lower=0)).clip(lower=0)
    )
    logistics = f.period("logistics", "delivery_date").merge(
        f.f("shipments").rename(columns={"id": "shipment_key"}),
        left_on="shipment_id",
        right_on="shipment_key",
    )
    logistics["month"] = pd.to_datetime(logistics.delivery_date).dt.strftime("%Y-%m")
    logistics["logistics_cost"] = logistics.cost_cents / 100
    movements = f.period("inventory_movements")
    monthly = grouped(logistics, "month", ["logistics_cost"])
    delivery = (
        logistics.groupby("month")
        .agg(deliveries=("shipment_id", "count"), on_time=("on_time", "sum"))
        .reset_index()
    )
    return f.result(
        "supply-chain",
        [
            kpi("Suppliers with receipts", len(score)),
            kpi(
                "Mean supplier score",
                score.supplier_score.mean() if len(score) else None,
                "number",
                "60% delivery + 25% accepted-unit quality + 15% lead-time score.",
            ),
            kpi(
                "On-time receipts",
                ratio(receipts.on_time.sum(), len(receipts)),
                "percent",
            ),
            kpi(
                "Average lead time",
                receipts.lead_days.mean() if len(receipts) else None,
                "number",
                "Calendar days.",
            ),
            kpi(
                "Accepted quality",
                ratio(
                    receipts.quantity.sum() - receipts.defect_units.sum(),
                    receipts.quantity.sum(),
                ),
                "percent",
            ),
            kpi("Logistics cost", logistics.logistics_cost.sum(), "money"),
            kpi("Shipments delivered", len(logistics)),
        ],
        [
            chart("Supplier scores", score, "supplier", ["supplier_score"]),
            chart("Supplier lead time", score, "supplier", ["lead_days"]),
            chart("Logistics cost", monthly, "month", ["logistics_cost"], "line"),
            chart(
                "Delivery performance",
                delivery,
                "month",
                ["deliveries", "on_time"],
                "line",
            ),
        ],
        [
            table("Supplier scorecards", score),
            table("Shipments and logistics", logistics),
            table("Inventory movements", movements),
        ],
        [
            "Quality means accepted units / received units. The current fixture has zero defects; quality is therefore 100%, not evidence of real-world supplier excellence.",
            "Supplier score weights and lead-time penalty are transparent management heuristics.",
        ],
    )


def leadership_module(f):
    employees = f.employees()
    teamids = set(employees.team_id)
    performance = f.period("team_performance", "month")
    performance = performance[performance.team_id.isin(teamids)]
    teams = f.f("teams").set_index("id")
    performance["team"] = performance.team_id.map(teams.name)
    performance["month_label"] = pd.to_datetime(performance.month).dt.strftime("%Y-%m")
    summary = (
        performance.groupby("team")
        .agg(
            performance=("average_score", "mean"),
            engagement=("average_satisfaction", "mean"),
            members=("active_members", "mean"),
        )
        .reset_index()
    )
    summary["team_health"] = (
        0.5 * summary.performance / 5 * 100 + 0.5 * summary.engagement / 10 * 100
    )
    individual = f.period("employee_performance", "month")
    individual = individual[individual.employee_id.isin(employees.id)]
    individual["department"] = individual.employee_id.map(
        employees.set_index("id").department
    )
    goals = (
        individual.groupby("department")[["goals_completed", "goals_assigned"]]
        .sum()
        .reset_index()
    )
    goals["goal_completion_percent"] = goals.apply(
        lambda r: ratio(r.goals_completed, r.goals_assigned), axis=1
    )
    trend = (
        performance.groupby("month_label")[["average_score", "average_satisfaction"]]
        .mean()
        .reset_index()
    )
    return f.result(
        "leadership",
        [
            kpi("Teams observed", len(summary)),
            kpi(
                "Performance",
                summary.performance.mean() if len(summary) else None,
                "number",
                "Scale 1–5.",
            ),
            kpi(
                "Engagement",
                summary.engagement.mean() if len(summary) else None,
                "number",
                "Satisfaction survey proxy, scale 1–10.",
            ),
            kpi(
                "Goal productivity",
                ratio(
                    individual.goals_completed.sum(), individual.goals_assigned.sum()
                ),
                "percent",
            ),
            kpi(
                "Team health",
                summary.team_health.mean() if len(summary) else None,
                "number",
                "Equal weights: normalized performance and engagement.",
            ),
            kpi("Teams needing attention", sum(summary.team_health < 65)),
        ],
        [
            chart("Team health", summary, "team", ["team_health"]),
            chart(
                "Performance and engagement",
                trend,
                "month_label",
                ["average_score", "average_satisfaction"],
                "line",
            ),
            chart(
                "Department goal completion",
                goals,
                "department",
                ["goal_completion_percent"],
            ),
        ],
        [
            table("Team comparison", summary),
            table("Department productivity", goals),
            table("Monthly team observations", performance),
        ],
        [
            "Leadership indicators summarize team outcomes; they do not establish a causal rating of individual leaders. Department filter selects whole teams."
        ],
        ["department"],
    )


def strategy_module(f):
    s = f.sales()
    revenue = s.revenue.sum()
    expenses = f.period("expenses").amount.sum()
    margin = ratio(s.profit.sum() - expenses, revenue)
    assumptions = f.f("business_assumptions").set_index("name").value
    recent = f.sales(f.end - timedelta(days=364), f.end)
    prior = f.sales(f.end - timedelta(days=729), f.end - timedelta(days=365))
    cats = recent.groupby(["category_id", "category"]).revenue.sum().reset_index()
    previous = prior.groupby("category_id").revenue.sum()
    cats["growth_percent"] = cats.apply(
        lambda r: ratio(
            r.revenue - previous.get(r.category_id, 0), previous.get(r.category_id, 0)
        ),
        axis=1,
    )
    cats["relative_share"] = cats.apply(
        lambda r: ratio(
            r.revenue / 12,
            assumptions.get(f"competitor_revenue_category_{r.category_id}", 0),
            1,
        ),
        axis=1,
    )
    cats["quadrant"] = cats.apply(
        lambda r: (
            ("Star" if r.relative_share >= 1 else "Question mark")
            if (r.growth_percent or 0) >= assumptions.get("bcg_growth_threshold", 10)
            else ("Cash cow" if r.relative_share >= 1 else "Dog")
        ),
        axis=1,
    )
    a = set(
        f.sales(f.end - timedelta(days=179), f.end - timedelta(days=90)).customer_id
    )
    b = set(f.sales(f.end - timedelta(days=89), f.end).customer_id)
    retention = ratio(len(a & b), len(a))
    logistics = f.period("logistics", "delivery_date").merge(
        f.f("shipments"), left_on="shipment_id", right_on="id"
    )
    training = f.period("training_assignments", "due_date")
    scorecard = pd.DataFrame(
        [
            {
                "perspective": p,
                "metric": m,
                "actual": a,
                "target": float(assumptions.get(t, 0)),
            }
            for p, m, a, t in [
                ("Financial", "Net margin %", margin, "target_net_margin"),
                ("Customer", "90-day retention %", retention, "target_retention"),
                (
                    "Internal",
                    "On-time delivery %",
                    ratio(logistics.on_time.sum(), len(logistics)),
                    "target_delivery",
                ),
                (
                    "Learning",
                    "Training completion %",
                    ratio(sum(training.status == "Completed"), len(training)),
                    "target_training",
                ),
            ]
        ]
    )
    scorecard["attainment_percent"] = scorecard.apply(
        lambda r: ratio(r.actual, r.target) if pd.notna(r.actual) else None, axis=1
    )
    records = f.f("strategic_records")
    objectives = records[records.kind.isin(["Objective", "Initiative"])]
    swot = records[~records.kind.isin(["Objective", "Initiative"])]
    return f.result(
        "strategy",
        [
            kpi("Strategic objectives", sum(records.kind == "Objective")),
            kpi("Initiatives", sum(records.kind == "Initiative")),
            kpi(
                "Average progress",
                objectives.progress.mean() if len(objectives) else None,
                "percent",
            ),
            kpi("Net margin", margin, "percent"),
            kpi("Targets achieved", sum(scorecard.actual >= scorecard.target)),
            kpi("SWOT observations", len(swot)),
        ],
        [
            chart("Balanced scorecard", scorecard, "perspective", ["actual", "target"]),
            chart(
                "BCG portfolio",
                cats,
                "relative_share",
                ["growth_percent", "revenue"],
                "scatter",
            ),
            chart("Initiative progress", objectives, "title", ["progress"]),
        ],
        [
            table("Balanced scorecard", scorecard),
            table("BCG matrix", cats),
            table("SWOT analysis", swot),
            table("Objectives and initiatives", objectives),
            table("Planning assumptions", f.f("business_assumptions")),
        ],
        [
            "BCG uses trailing 12-month internal category growth as a market-growth proxy and persisted illustrative competitor revenue. It is a scenario matrix, not validated external market-share analysis.",
            "Management records are current plans; the date filter applies to performance facts. Edit objectives, initiatives, SWOT and planning assumptions in this workspace.",
        ],
    )


def knowledge_module(f):
    docs = f.f("knowledge_documents")
    meta = f.f("document_metadata").drop(columns="id")
    docs = (
        docs.merge(meta, on="document_id")
        if "document_id" in docs
        else docs.merge(meta, left_on="id", right_on="document_id", how="left")
    )
    docs["category"] = docs.category.fillna("Uncategorized")
    docs["document_type"] = docs.document_type.fillna("Document")
    docs["owner"] = docs.owner_id.map(f.f("users").set_index("id").email)
    dates = pd.to_datetime(docs.updated_on)
    filtered = docs[
        (dates.isna())
        | ((dates >= pd.Timestamp(f.start)) & (dates <= pd.Timestamp(f.end)))
    ].copy()
    categories = filtered.groupby("category").size().rename("documents").reset_index()
    types = filtered.groupby("document_type").size().rename("documents").reset_index()
    return f.result(
        "knowledge",
        [
            kpi("Documents", len(filtered)),
            kpi("Categories", filtered.category.nunique()),
            kpi("FAQ records", sum(filtered.document_type == "FAQ")),
            kpi("Best practices", sum(filtered.document_type == "Best practice")),
            kpi("Owners", filtered.owner_id.nunique()),
        ],
        [
            chart("Repository categories", categories, "category", ["documents"]),
            chart("Knowledge types", types, "document_type", ["documents"], "pie"),
        ],
        [table("Document repository", filtered)],
        [
            "Dates filter document update dates; legacy documents without metadata remain visible. Search covers title, content, category and tags. Documents are stored as plain text, not executed HTML."
        ],
    )


def compliance_module(f):
    records = f.f("compliance_records").merge(
        f.f("compliance_tracking").drop(columns="id"),
        left_on="id",
        right_on="record_id",
        how="left",
    )
    records["owner"] = records.owner_id.map(f.f("users").set_index("id").email)
    records["days_until_due"] = (
        pd.to_datetime(records.due_date) - pd.Timestamp(f.end)
    ).dt.days
    records["alert"] = records.apply(
        lambda r: (
            "Complete"
            if r.status == "Complete"
            else (
                "Overdue"
                if r.days_until_due < 0
                else "Due soon" if r.days_until_due <= r.reminder_days else "Scheduled"
            )
        ),
        axis=1,
    )
    selected = between(records, f.start, f.end, "due_date")
    contracts = f.f("contracts")
    contracts = contracts[
        (pd.to_datetime(contracts.start_date) <= pd.Timestamp(f.end))
        & (pd.to_datetime(contracts.end_date) >= pd.Timestamp(f.start))
    ]
    contracts["days_to_expiry"] = (
        pd.to_datetime(contracts.end_date) - pd.Timestamp(f.end)
    ).dt.days
    contracts["supplier"] = contracts.supplier_id.map(
        f.f("suppliers").set_index("id").name
    )
    status = selected.groupby("status").size().rename("records").reset_index()
    risk = selected.groupby("risk").size().rename("records").reset_index()
    alerts = records[
        (records.status != "Complete")
        & (records.days_until_due <= records.reminder_days)
    ]
    return f.result(
        "compliance",
        [
            kpi("Controls due in period", len(selected)),
            kpi(
                "Completion",
                ratio(sum(selected.status == "Complete"), len(selected)),
                "percent",
            ),
            kpi(
                "Overdue open controls",
                sum((records.status != "Complete") & (records.days_until_due < 0)),
            ),
            kpi(
                "High-risk open controls",
                sum((records.status != "Complete") & (records.risk == "High")),
            ),
            kpi("Contracts in period", len(contracts)),
            kpi(
                "Expiring in 30 days",
                sum((contracts.days_to_expiry >= 0) & (contracts.days_to_expiry <= 30)),
            ),
        ],
        [
            chart("Control status", status, "status", ["records"], "pie"),
            chart("Risk distribution", risk, "risk", ["records"]),
            chart(
                "Reminder alerts",
                alerts.groupby("alert").size().rename("records").reset_index(),
                "alert",
                ["records"],
            ),
        ],
        [
            table("Compliance records", selected),
            table("Reminders and alerts", alerts),
            table("Supplier contracts", contracts),
        ],
        [
            "Business compliance tracking only, not legal advice. Status is the latest recorded status, not a historical legal determination.",
            "Dates filter controls by due date and contracts by overlapping validity; reminders use selected end date and include earlier overdue controls. No emails are sent.",
        ],
    )


BUILDERS = {
    "sales": sales_module,
    "customers": customer_module,
    "finance": finance_module,
    "hr": hr_module,
    "marketing": marketing_module,
    "digital-marketing": lambda f: marketing_module(f, True),
    "operations": operations_module,
    "supply-chain": supply_module,
    "strategy": strategy_module,
    "leadership": leadership_module,
    "knowledge": knowledge_module,
    "compliance": compliance_module,
}


def build_module(db, module, start=None, end=None, **filters):
    return BUILDERS[module](Facts(db, start, end, **filters))
