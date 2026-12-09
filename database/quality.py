"""Executable data contracts and accrual-to-cash reconciliation.

Run: python -m database.quality --output docs/data-quality.json
Exit code is nonzero when any contract fails.
"""

from collections import defaultdict
from datetime import timedelta
from calendar import monthrange
import math
from sqlalchemy import select, UniqueConstraint
from backend.app.db import Base, SessionLocal
from backend.app import models
from database.generate import cents, month_start, month_end, START, END

# Volatile operational tables are deliberately excluded from deterministic demo-data validation.
OPERATIONAL_TABLES = frozenset({"user_presence", "databricks_connections"})


def validate_database(db):
    # Presence is volatile operational state, not part of the deterministic
    # synthetic business dataset. It has a user_id key rather than an id column.
    data = {
        t.name: [dict(r) for r in db.execute(select(t).order_by(t.c.id)).mappings()]
        for t in Base.metadata.sorted_tables
        if t.name not in OPERATIONAL_TABLES
    }
    return validate(data)


def validate(data):
    failures = []
    checks = 0

    def check(condition, message):
        nonlocal checks
        checks += 1
        if not condition and len(failures) < 100:
            failures.append(message)

    lookup = {name: {r["id"]: r for r in rows} for name, rows in data.items()}

    def get(table, id):
        return lookup.get(table, {}).get(id, {})

    required = [
        "customers",
        "products",
        "categories",
        "orders",
        "order_items",
        "sales",
        "revenues",
        "employees",
        "departments",
        "branches",
        "suppliers",
        "supplier_performance",
        "inventory",
        "inventory_movements",
        "inventory_snapshots",
        "warehouses",
        "shipments",
        "logistics",
        "expenses",
        "financial_transactions",
        "budgets",
        "marketing_campaigns",
        "digital_campaign_metrics",
        "website_metrics",
        "employee_attendance",
        "employee_performance",
        "employee_satisfaction",
        "employee_training",
        "employee_employment",
        "payroll",
        "teams",
        "team_performance",
        "compliance_records",
        "contracts",
        "knowledge_documents",
        "purchase_receipts",
    ]
    for name in required:
        check(bool(data.get(name)), f"{name}: required dataset is empty")
    for table in Base.metadata.sorted_tables:
        rows = data.get(table.name, [])
        check(
            len(rows) == len(lookup.get(table.name, {})),
            table.name + ": duplicate primary keys",
        )
        for column in table.columns:
            if not column.nullable:
                check(
                    all(row.get(column.name) is not None for row in rows),
                    f"{table.name}.{column.name}: unexpected NULL",
                )
            for fk in column.foreign_keys:
                target = lookup.get(fk.column.table.name, {})
                check(
                    all(
                        row.get(column.name) is None or row[column.name] in target
                        for row in rows
                    ),
                    f"{table.name}.{column.name}: orphan foreign key",
                )
        check(
            all(
                not isinstance(value, float) or math.isfinite(value)
                for row in rows
                for value in row.values()
            ),
            table.name + ": non-finite numeric value",
        )
        unique_groups = [
            tuple(c.name for c in con.columns)
            for con in table.constraints
            if isinstance(con, UniqueConstraint)
        ]
        unique_groups += [
            tuple(c.name for c in ix.columns) for ix in table.indexes if ix.unique
        ]
        for columns in unique_groups:
            values = [
                tuple(row[c] for c in columns)
                for row in rows
                if all(row.get(c) is not None for c in columns)
            ]
            check(
                len(values) == len(set(values)),
                f"{table.name}: duplicate natural key {columns}",
            )
    # Avoid obscuring structural damage behind arithmetic KeyErrors.
    if failures:
        return {
            "passed": False,
            "checks": checks,
            "failures": failures,
            "counts": {k: len(v) for k, v in data.items()},
        }
    check(
        all(p["price"] > 0 and 0 < p["cost"] <= p["price"] for p in data["products"]),
        "Invalid product price or unit cost",
    )
    check(all(e["amount"] >= 0 for e in data["expenses"]), "Negative operating expense")
    check(
        all(
            1 <= e["satisfaction"] <= 10
            and 0 <= e["overtime"] <= 80
            and e["salary"] > 0
            for e in data["employees"]
        ),
        "Invalid employee attributes",
    )
    items = defaultdict(list)
    for item in data["order_items"]:
        items[item["order_id"]].append(item)
        check(
            item["quantity"] > 0
            and cents(item["unit_price"]) > 0
            and cents(item["unit_cost"]) > 0,
            f"order item {item['id']}: invalid values",
        )
    sales_by_order = {s["order_id"]: s for s in data["sales"]}
    revenue_by_sale = {s["sale_id"]: s for s in data["revenues"]}
    check(set(items) == set(lookup["orders"]), "Every order must have items")
    check(
        set(sales_by_order) == set(lookup["orders"]),
        "Sales must cover orders exactly once",
    )
    check(
        set(revenue_by_sale) == set(lookup["sales"]),
        "Revenue must cover sales exactly once",
    )
    attributed = defaultdict(lambda: [0, 0])
    web = defaultdict(lambda: [0, 0])
    for o in data["orders"]:
        check(
            START <= o["date"] <= END
            and get("customers", o["customer_id"])["joined"] <= o["date"],
            f"order {o['id']}: date precedes customer or outside history",
        )
        s = sales_by_order.get(o["id"])
        if not s:
            continue
        amount = sum(x["quantity"] * cents(x["unit_price"]) for x in items[o["id"]])
        cost = sum(x["quantity"] * cents(x["unit_cost"]) for x in items[o["id"]])
        check(
            s["total_cents"] == amount
            and s["cost_cents"] == cost
            and s["date"] == o["date"],
            f"order {o['id']}: item totals do not reconcile to sales",
        )
        rev = revenue_by_sale.get(s["id"])
        check(
            rev is not None
            and rev["amount_cents"] == amount
            and rev["date"] == s["date"],
            f"sale {s['id']}: revenue mismatch",
        )
        if s["campaign_id"]:
            attributed[(s["campaign_id"], s["date"])][0] += 1
            attributed[(s["campaign_id"], s["date"])][1] += amount
        if o["channel"] == "Online":
            web[o["date"]][0] += 1
            web[o["date"]][1] += amount
    check(
        (
            max(o["date"] for o in data["orders"])
            - min(o["date"] for o in data["orders"])
        ).days
        >= 730,
        "History shorter than 24 months",
    )
    # Each physical sales issue and receipt has exactly one source-linked movement.
    sale_movements = {
        m["order_item_id"]: m
        for m in data["inventory_movements"]
        if m["kind"] == "sale"
    }
    receipt_movements = {
        m["receipt_id"]: m
        for m in data["inventory_movements"]
        if m["kind"] == "receipt"
    }
    check(
        set(sale_movements) == set(lookup["order_items"]),
        "Missing or additional sales stock issues",
    )
    check(
        set(receipt_movements) == set(lookup["purchase_receipts"]),
        "Missing or additional receipt stock movements",
    )
    for iid, m in sale_movements.items():
        item = get("order_items", iid)
        order = get("orders", item["order_id"])
        check(
            m["product_id"] == item["product_id"]
            and m["warehouse_id"] == order["branch_id"]
            and m["date"] == order["date"]
            and m["quantity_delta"] == -item["quantity"]
            and m["unit_cost_cents"] == cents(item["unit_cost"]),
            f"Inventory issue {iid}: source mismatch",
        )
    supplier_groups = defaultdict(list)
    for receipt in data["purchase_receipts"]:
        p = get("products", receipt["product_id"])
        m = receipt_movements.get(receipt["id"], {})
        check(
            receipt["supplier_id"] == p["supplier_id"]
            and receipt["unit_cost_cents"] == cents(p["cost"]),
            f"receipt {receipt['id']}: supplier or cost mismatch",
        )
        check(
            receipt["ordered_date"]
            <= receipt["promised_date"]
            <= receipt["received_date"]
            and receipt["on_time"]
            == (receipt["received_date"] <= receipt["promised_date"]),
            f"receipt {receipt['id']}: lead time mismatch",
        )
        check(
            m.get("quantity_delta") == receipt["quantity"] - receipt["defect_units"]
            and m.get("product_id") == receipt["product_id"]
            and m.get("warehouse_id") == receipt["warehouse_id"]
            and m.get("date") == receipt["received_date"],
            f"receipt {receipt['id']}: inventory mismatch",
        )
        supplier_groups[
            (receipt["supplier_id"], month_start(receipt["received_date"]))
        ].append(receipt)
    actual_supplier = {
        (x["supplier_id"], x["month"]): x for x in data["supplier_performance"]
    }
    check(
        set(actual_supplier) == set(supplier_groups),
        "Supplier performance month coverage mismatch",
    )
    for key, group in supplier_groups.items():
        p = actual_supplier.get(key, {})
        check(
            p.get("deliveries") == len(group)
            and p.get("on_time_deliveries") == sum(x["on_time"] for x in group)
            and p.get("received_units") == sum(x["quantity"] for x in group),
            f"Supplier scorecard mismatch {key}",
        )
    movements = sorted(data["inventory_movements"], key=lambda x: (x["date"], x["id"]))
    balances = defaultdict(int)
    monthly = {}
    opening_value = 0
    pos = 0
    for m in sorted({s["month"] for s in data["inventory_snapshots"]}):
        while pos < len(movements) and movements[pos]["date"] <= month_end(m):
            row = movements[pos]
            key = (row["product_id"], row["warehouse_id"])
            balances[key] += row["quantity_delta"]
            check(balances[key] >= 0, f"Negative stock after movement {row['id']}")
            if row["kind"] == "opening":
                opening_value += row["quantity_delta"] * row["unit_cost_cents"]
            pos += 1
        for key, qty in balances.items():
            monthly[(*key, m)] = qty
    snapshot_keys = {
        (x["product_id"], x["warehouse_id"], x["month"])
        for x in data["inventory_snapshots"]
    }
    check(snapshot_keys == set(monthly), "Monthly inventory snapshot coverage mismatch")
    for snap in data["inventory_snapshots"]:
        key = (snap["product_id"], snap["warehouse_id"], snap["month"])
        check(
            snap["stock"] == monthly[key]
            and snap["value_cents"]
            == snap["stock"] * cents(get("products", snap["product_id"])["cost"]),
            f"Inventory snapshot mismatch {key}",
        )
    check(
        set(balances)
        == {(x["product_id"], x["warehouse_id"]) for x in data["inventory"]},
        "Closing inventory coverage mismatch",
    )
    for inv in data["inventory"]:
        check(
            inv["stock"] == balances[(inv["product_id"], inv["warehouse_id"])],
            f"Closing stock mismatch {inv['id']}",
        )
    # Campaign totals come exclusively from order attribution and recorded spend.
    campaign_metrics = defaultdict(lambda: [0, 0, 0])
    periods = {p["campaign_id"]: p for p in data["campaign_periods"]}
    for m in data["digital_campaign_metrics"]:
        key = (m["campaign_id"], m["date"])
        expected = attributed[key]
        check(
            m["conversions"] == expected[0] and m["revenue_cents"] == expected[1],
            f"Digital attribution mismatch {key}",
        )
        check(
            m["impressions"] >= m["clicks"] >= m["conversions"] >= 0
            and m["spend_cents"] >= 0,
            f"Digital funnel invalid {key}",
        )
        period = periods[m["campaign_id"]]
        check(
            period["start_date"] <= m["date"] <= period["end_date"],
            f"Digital date outside campaign {key}",
        )
        agg = campaign_metrics[m["campaign_id"]]
        agg[0] += m["conversions"]
        agg[1] += m["revenue_cents"]
        agg[2] += m["spend_cents"]
    check(
        set(campaign_metrics) == set(lookup["marketing_campaigns"]),
        "Campaign coverage mismatch",
    )
    for c in data["marketing_campaigns"]:
        conversions, revenue, spend = campaign_metrics[c["id"]]
        check(
            conversions == c["conversions"]
            and revenue == cents(c["attributed_revenue"])
            and spend == cents(c["spend"]),
            f"Campaign {c['id']}: aggregate mismatch",
        )
        check(
            cents(get("expenses", periods[c["id"]]["expense_id"])["amount"]) == spend,
            f"Campaign {c['id']}: expense mismatch",
        )
    for w in data["website_metrics"]:
        check(
            [w["orders"], w["revenue_cents"]] == web[w["date"]]
            and w["pageviews"] >= w["sessions"] >= w["orders"],
            f"Website mismatch {w['date']}",
        )
    check(
        len(data["website_metrics"]) == (END - START).days + 1,
        "Website daily coverage gap",
    )
    employment = {x["employee_id"]: x for x in data["employee_employment"]}
    for e in data["employees"]:
        life = employment[e["id"]]
        check(
            e["left_company"] == (life["exit_date"] is not None)
            and cents(e["salary"]) == life["monthly_salary_cents"],
            f"Employee {e['id']}: lifecycle mismatch",
        )
        check(
            life["exit_date"] is None or life["exit_date"] >= life["hire_date"],
            f"Employee {e['id']}: exit before hire",
        )
    for name in ["employee_attendance", "employee_training"]:
        for row in data[name]:
            life = employment[row["employee_id"]]
            check(
                max(START, life["hire_date"])
                <= row["date"]
                <= min(END, life["exit_date"] or END),
                f'{name} {row["id"]}: record outside employment',
            )
    for row in data["payroll"]:
        life = employment[row["employee_id"]]
        m = row["month"]
        active_days = (
            min(month_end(m), life["exit_date"] or END)
            - max(m, life["hire_date"], START)
        ).days + 1
        expected = round(
            life["monthly_salary_cents"] * active_days / monthrange(m.year, m.month)[1]
        )
        check(
            row["paid_days"] == active_days
            and row["gross_cents"] == expected
            and cents(get("expenses", row["expense_id"])["amount"]) == expected,
            f"Payroll {row['id']}: amount mismatch",
        )
    expected_payroll = {
        (e["employee_id"], m.replace(day=1))
        for e in data["employee_employment"]
        for m in sorted({x["month"] for x in data["payroll"]})
        if max(m, e["hire_date"], START) <= min(month_end(m), e["exit_date"] or END)
    }
    payroll_keys = {(x["employee_id"], x["month"]) for x in data["payroll"]}
    check(payroll_keys == expected_payroll, "Missing active employee payroll month")
    for name in ["employee_performance", "employee_satisfaction"]:
        check(
            {(x["employee_id"], x["month"]) for x in data[name]} == payroll_keys,
            name + ": active month coverage mismatch",
        )
    for row in data["employee_training"]:
        check(
            row["cost_cents"] == cents(get("expenses", row["expense_id"])["amount"]),
            f"Training expense mismatch {row['id']}",
        )
    performance = {
        (p["employee_id"], p["month"]): p for p in data["employee_performance"]
    }
    satisfaction = {
        (p["employee_id"], p["month"]): p for p in data["employee_satisfaction"]
    }
    team_months = defaultdict(list)
    for key, p in performance.items():
        team_months[(employment[p["employee_id"]]["team_id"], p["month"])].append(
            (p["score"], satisfaction[key]["score"])
        )
    check(
        {(x["team_id"], x["month"]) for x in data["team_performance"]}
        == set(team_months),
        "Team month coverage mismatch",
    )
    for row in data["team_performance"]:
        group = team_months[(row["team_id"], row["month"])]
        check(
            row["active_members"] == len(group)
            and abs(row["average_score"] - sum(x[0] for x in group) / len(group))
            < 0.0001
            and abs(row["average_satisfaction"] - sum(x[1] for x in group) / len(group))
            < 0.0001,
            f"Team performance mismatch {row['id']}",
        )
    for row in data["logistics"]:
        shipment = get("shipments", row["shipment_id"])
        order = get("orders", shipment["order_id"])
        suppliers = {
            get("products", x["product_id"])["supplier_id"] for x in items[order["id"]]
        }
        check(
            shipment["supplier_id"] in suppliers
            and shipment["delivery_days"]
            == (row["delivery_date"] - row["dispatch_date"]).days
            and shipment["on_time"] == (row["delivery_date"] <= row["promised_date"]),
            f"Shipment {shipment['id']}: source/delivery mismatch",
        )
        check(
            row["dispatch_date"] == order["date"]
            and row["cost_cents"]
            == cents(get("expenses", row["expense_id"])["amount"]),
            f"Logistics expense mismatch {row['id']}",
        )
    settled_revenue = set()
    paid_expenses = set()
    paid_receipts = set()
    cash = 0
    opening_cash = 0
    for tx in sorted(
        data["financial_transactions"], key=lambda x: (x["date"], x["id"])
    ):
        check(
            START <= tx["date"] <= END,
            f"Cash transaction outside observation period {tx['id']}",
        )
        if tx["kind"] == "customer_receipt":
            source = get("revenues", tx["revenue_id"])
            settled_revenue.add(source["id"])
            check(
                tx["amount_cents"] == source["amount_cents"]
                and tx["date"] >= source["date"],
                f"Cash receipt mismatch {tx['id']}",
            )
        elif tx["kind"] == "expense_payment":
            source = get("expenses", tx["expense_id"])
            paid_expenses.add(source["id"])
            check(
                tx["amount_cents"] == -cents(source["amount"])
                and tx["date"] >= source["date"],
                f"Expense payment mismatch {tx['id']}",
            )
        elif tx["kind"] == "supplier_payment":
            source = get("purchase_receipts", tx["receipt_id"])
            paid_receipts.add(source["id"])
            check(
                tx["amount_cents"] == -source["quantity"] * source["unit_cost_cents"]
                and tx["date"] >= source["received_date"],
                f"Supplier payment mismatch {tx['id']}",
            )
        else:
            opening_cash += tx["amount_cents"]
        cash += tx["amount_cents"]
        check(cash >= 0, f"Negative cash without borrowing at transaction {tx['id']}")
    expected_receipts = {
        x["id"]
        for x in data["revenues"]
        if x["date"]
        + timedelta(
            days={"Retail": 0, "Online": 2, "Marketplace": 14}[
                get("orders", get("sales", x["sale_id"])["order_id"])["channel"]
            ]
        )
        <= END
    }
    expected_expenses = {
        x["id"]
        for x in data["expenses"]
        if x["date"] + timedelta(days=5 if x["category"] == "Payroll" else 7) <= END
    }
    expected_suppliers = {
        x["id"]
        for x in data["purchase_receipts"]
        if x["received_date"] + timedelta(days=30) <= END
    }
    check(
        settled_revenue == expected_receipts,
        "Cash customer settlements missing or prematurely recorded",
    )
    check(
        paid_expenses == expected_expenses,
        "Cash expense settlements missing or prematurely recorded",
    )
    check(
        paid_receipts == expected_suppliers,
        "Cash supplier settlements missing or prematurely recorded",
    )
    revenue = sum(x["amount_cents"] for x in data["revenues"])
    cogs = sum(x["cost_cents"] for x in data["sales"])
    expenses = sum(cents(x["amount"]) for x in data["expenses"])
    inventory = sum(
        x["stock"] * cents(get("products", x["product_id"])["cost"])
        for x in data["inventory"]
    )
    purchases = sum(
        x["quantity"] * x["unit_cost_cents"] for x in data["purchase_receipts"]
    )
    ar = sum(
        x["amount_cents"] for x in data["revenues"] if x["id"] not in settled_revenue
    )
    ap = sum(
        cents(x["amount"]) for x in data["expenses"] if x["id"] not in paid_expenses
    ) + sum(
        x["quantity"] * x["unit_cost_cents"]
        for x in data["purchase_receipts"]
        if x["id"] not in paid_receipts
    )
    profit = revenue - cogs - expenses
    check(
        opening_value + purchases - cogs == inventory,
        "Inventory valuation does not reconcile opening + purchases - COGS",
    )
    check(
        profit - ar - (inventory - opening_value) + ap == cash - opening_cash,
        "Accrual profit to operating cash-flow bridge does not reconcile",
    )
    rates = {}
    for label, poor in [("reliable", False), ("at_risk", True)]:
        group = [
            x
            for x in data["purchase_receipts"]
            if (get("suppliers", x["supplier_id"])["on_time_rate"] < 0.8) == poor
        ]
        rates[label] = (
            round(sum(x["on_time"] for x in group) / len(group) * 100, 2)
            if group
            else 0
        )
    check(
        rates["reliable"] > rates["at_risk"] + 10,
        "Deliberate supplier reliability pattern absent",
    )
    return {
        "passed": not failures,
        "checks": checks,
        "failures": failures,
        "period": {"start": str(START), "end": str(END)},
        "currency": "INR",
        "counts": {k: len(v) for k, v in data.items()},
        "metrics": {
            "total_revenue": revenue / 100,
            "total_orders": len(data["orders"]),
            "total_customers": len(data["customers"]),
            "purchasing_customers": len({o["customer_id"] for o in data["orders"]}),
            "employee_count": len(data["employees"]),
            "active_employee_count": sum(
                not e["left_company"] for e in data["employees"]
            ),
            "cost_of_goods_sold": cogs / 100,
            "total_expenses": expenses / 100,
            "net_profit": profit / 100,
            "average_order_value": round(revenue / len(data["orders"]) / 100, 2),
            "inventory_value": inventory / 100,
            "opening_inventory_value": opening_value / 100,
            "inventory_purchases": purchases / 100,
            "accounts_receivable": ar / 100,
            "accounts_payable": ap / 100,
            "opening_cash": opening_cash / 100,
            "closing_cash": cash / 100,
            "operating_cash_flow": (cash - opening_cash) / 100,
        },
        "supplier_on_time_percent": rates,
    }


if __name__ == "__main__":
    import argparse, json
    from pathlib import Path

    p = argparse.ArgumentParser()
    p.add_argument("--output", default="data/quality-report.json")
    args = p.parse_args()
    with SessionLocal() as db:
        report = validate_database(db)
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps(report, indent=2, default=str))
    raise SystemExit(0 if report["passed"] else 1)
