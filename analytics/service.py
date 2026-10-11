import pandas as pd
from sqlalchemy import select, func
from backend.app.models import (
    Order,
    OrderItem,
    Product,
    Customer,
    Expense,
    Employee,
    Shipment,
    Inventory,
)


def sales_frame(db, start=None, end=None):
    q = (
        select(
            Order.id.label("order_id"),
            Order.date,
            Order.customer_id,
            Order.channel,
            Product.name.label("product"),
            OrderItem.quantity,
            OrderItem.unit_price,
            OrderItem.unit_cost,
        )
        .join(OrderItem, Order.id == OrderItem.order_id)
        .join(Product, Product.id == OrderItem.product_id)
    )
    if start:
        q = q.where(Order.date >= start)
    if end:
        q = q.where(Order.date <= end)
    frame = pd.read_sql(q, db.connection())
    frame["revenue"] = frame.quantity * frame.unit_price
    frame["cost"] = frame.quantity * frame.unit_cost
    return frame


def summary(db, start=None, end=None):
    f = sales_frame(db, start, end)
    q = select(func.coalesce(func.sum(Expense.amount), 0))
    if start:
        q = q.where(Expense.date >= start)
    if end:
        q = q.where(Expense.date <= end)
    expenses = float(db.scalar(q))
    revenue = float(f.revenue.sum())
    cost = float(f.cost.sum())
    if f.empty:
        trend = []
        top = []
        channels = []
        low = []
        customers = []
    else:
        f["month"] = pd.to_datetime(f.date).dt.strftime("%Y-%m")
        trend = (
            f.groupby("month")
            .agg(revenue=("revenue", "sum"), cost=("cost", "sum"))
            .reset_index()
            .round(2)
            .to_dict("records")
        )
        p = (
            f.groupby("product")
            .agg(revenue=("revenue", "sum"), cost=("cost", "sum"))
            .reset_index()
        )
        p["profit"] = p.revenue - p.cost
        top = p.nlargest(7, "revenue").round(2).to_dict("records")
        low = p.nsmallest(5, "profit").round(2).to_dict("records")
        channels = (
            f.groupby("channel").revenue.sum().reset_index().round(2).to_dict("records")
        )
        customers = (
            f.groupby("customer_id")
            .revenue.sum()
            .nlargest(5)
            .reset_index()
            .round(2)
            .to_dict("records")
        )
    margin = (revenue - cost - expenses) / revenue * 100 if revenue else 0
    employees = db.scalar(select(func.count(Employee.id))) or 1
    attrition = (
        100
        * db.scalar(
            select(func.count(Employee.id)).where(Employee.left_company == True)
        )
        / employees
    )
    deliveries = db.scalar(select(func.count(Shipment.id))) or 1
    delivery = (
        100
        * db.scalar(select(func.count(Shipment.id)).where(Shipment.on_time == True))
        / deliveries
    )
    inventory = db.scalar(select(func.count(Inventory.id))) or 1
    available = (
        100
        * db.scalar(
            select(func.count(Inventory.id)).where(
                Inventory.stock >= Inventory.reorder_point
            )
        )
        / inventory
    )
    health = (
        0.4 * max(0, min(100, margin / 25 * 100))
        + 0.25 * delivery
        + 0.2 * available
        + 0.15 * (100 - attrition)
        if revenue
        else 0
    )
    return {
        "revenue": round(revenue, 2),
        "gross_profit": round(revenue - cost, 2),
        "net_profit": round(revenue - cost - expenses, 2),
        "profit_margin": round(margin, 2),
        "expenses": round(expenses, 2),
        "orders": int(f.order_id.nunique()),
        "customers": int(f.customer_id.nunique()),
        "health_score": round(health, 1),
        "health_factors": {
            "margin_percent": round(margin, 2),
            "on_time_delivery_percent": round(delivery, 2),
            "stock_availability_percent": round(available, 2),
            "workforce_stability_percent": round(100 - attrition, 2),
        },
        "trend": trend,
        "top_products": top,
        "underperforming": low,
        "top_customers": customers,
        "channels": channels,
    }
