"""Read models built from linked enterprise facts, not synthetic KPI constants."""

from collections import defaultdict
from datetime import date
from sqlalchemy import select, func
from backend.app.db import Base
from backend.app.models import Customer, Order, Campaign
from database.generate import END


def table(name):
    return Base.metadata.tables[name]


def rfm(db, start=None, end=None):
    as_of = end or END
    sales = table("sales")
    q = (
        select(
            Order.customer_id.label("customer_id"),
            func.max(Order.date).label("last_purchase"),
            func.count(Order.id).label("frequency"),
            func.sum(sales.c.total_cents).label("monetary_cents"),
        )
        .join(sales, Order.id == sales.c.order_id)
        .where(Order.date <= as_of)
    )
    if start:
        q = q.where(Order.date >= start)
    grouped = q.group_by(Order.customer_id).subquery()
    rows = db.execute(
        select(
            Customer.id,
            Customer.name,
            grouped.c.last_purchase,
            grouped.c.frequency,
            grouped.c.monetary_cents,
        )
        .outerjoin(grouped, Customer.id == grouped.c.customer_id)
        .where(Customer.joined <= as_of)
        .order_by(grouped.c.monetary_cents.desc(), Customer.id)
    ).mappings()
    return [
        {
            "customer_id": r["id"],
            "customer": r["name"],
            "recency_days": (
                (as_of - r["last_purchase"]).days if r["last_purchase"] else None
            ),
            "frequency": r["frequency"] or 0,
            "monetary_value": int(r["monetary_cents"] or 0) / 100,
        }
        for r in rows
    ]


def campaign_roi(db, start=None, end=None):
    digital = table("digital_campaign_metrics")
    sales = table("sales")
    dq = select(
        digital.c.campaign_id,
        func.sum(digital.c.spend_cents).label("spend"),
        func.sum(digital.c.revenue_cents).label("revenue"),
        func.sum(digital.c.conversions).label("conversions"),
    ).group_by(digital.c.campaign_id)
    sq = select(
        sales.c.campaign_id, func.sum(sales.c.cost_cents).label("cost")
    ).group_by(sales.c.campaign_id)
    if start:
        dq = dq.where(digital.c.date >= start)
        sq = sq.where(sales.c.date >= start)
    if end:
        dq = dq.where(digital.c.date <= end)
        sq = sq.where(sales.c.date <= end)
    costs = {r.campaign_id: int(r.cost) for r in db.execute(sq)}
    campaigns = {c.id: c for c in db.scalars(select(Campaign))}
    result = []
    for row in db.execute(dq):
        cost = costs.get(row.campaign_id, 0)
        # PostgreSQL SUM(bigint) is Decimal; normalize exact paise before display conversion.
        spend, revenue = int(row.spend), int(row.revenue)
        c = campaigns[row.campaign_id]
        result.append(
            {
                "campaign_id": c.id,
                "campaign": c.name,
                "channel": c.channel,
                "spend": spend / 100,
                "attributed_revenue": revenue / 100,
                "attributed_cost": cost / 100,
                "conversions": row.conversions,
                "roas": round(revenue / spend, 2) if spend else None,
                "contribution_roi_percent": (
                    round((revenue - cost - spend) / spend * 100, 2)
                    if spend
                    else None
                ),
            }
        )
    return sorted(result, key=lambda x: x["campaign_id"])


def cash_flow(db, start=None, end=None):
    transactions = table("financial_transactions")
    monthly = defaultdict(lambda: {"inflow": 0, "outflow": 0})
    balance = 0
    rows = db.execute(
        select(transactions).order_by(transactions.c.date, transactions.c.id)
    ).mappings()
    for row in rows:
        if end and row["date"] > end:
            continue
        if (start and row["date"] < start) or row["kind"] == "opening_cash":
            balance += row["amount_cents"]
            continue
        group = monthly[row["date"].strftime("%Y-%m")]
        group["inflow" if row["amount_cents"] >= 0 else "outflow"] += abs(
            row["amount_cents"]
        )
    result = []
    for month, values in sorted(monthly.items()):
        close = balance + values["inflow"] - values["outflow"]
        result.append(
            {
                "month": month,
                "opening_cash": balance / 100,
                "cash_inflow": values["inflow"] / 100,
                "cash_outflow": values["outflow"] / 100,
                "net_cash_flow": (close - balance) / 100,
                "closing_cash": close / 100,
            }
        )
        balance = close
    return result


def temporal_records(db, name, start=None, end=None, limit=150):
    source = table(name)
    column = source.c.get("date")
    if column is None:
        column = source.c.get("month")
    q = select(source)
    if column is not None:
        if start:
            q = q.where(column >= start)
        if end:
            q = q.where(column <= end)
        q = q.order_by(column.desc(), source.c.id)
    else:
        q = q.order_by(source.c.id)
    rows = []
    for row in db.execute(q.limit(limit)).mappings():
        # UI reports INR; raw facts retain integer paise in storage.
        rows.append(
            {
                k.removesuffix("_cents") if k.endswith("_cents") else k: (
                    v / 100 if k.endswith("_cents") and v is not None else v
                )
                for k, v in row.items()
            }
        )
    return rows
