"""Pure deterministic enterprise generator. No database or secrets required.

Usage: python -m database.generate --output data/generated --seed 360
All monetary business calculations use integer paise (INR cents).
"""

from collections import defaultdict
from datetime import date, timedelta
from calendar import monthrange
from pathlib import Path
import argparse
import csv
import hashlib
import json
import random

VERSION = "enterprise-v2"
START = date(2024, 1, 1)
END = date(2026, 6, 30)


def cents(value):
    from decimal import Decimal, ROUND_HALF_UP

    return int(
        (Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    )


def month_start(d):
    return d.replace(day=1)


def month_end(d):
    return d.replace(day=monthrange(d.year, d.month)[1])


def days(start, end):
    for n in range((end - start).days + 1):
        yield start + timedelta(days=n)


def fingerprint(data):
    encoded = json.dumps(
        data, default=str, sort_keys=True, separators=(",", ":")
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def generate(seed=360):
    r = random.Random(seed)
    data = defaultdict(list)

    def add(table, **values):
        row = {"id": len(data[table]) + 1, **values}
        data[table].append(row)
        return row

    def expense(d, category, amount):
        return add("expenses", date=d, category=category, amount=amount / 100)["id"]

    months = [date(2024 + m // 12, 1 + m % 12, 1) for m in range(30)]
    for name in ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai"]:
        add("branches", name=name)
    for name in ["Sales", "Finance", "People", "Marketing", "Operations"]:
        add("departments", name=name)
    for name in ["Loyal", "Growing", "At risk"]:
        add("customer_segments", name=name)
    for name in ["Electronics", "Home & Living", "Fashion", "Beauty", "Sports"]:
        add("categories", name=name)
    for i in range(1, 25):
        add(
            "suppliers",
            name=f"Synthetic Supply Partner {i:02}",
            on_time_rate=0.62 if i % 6 == 0 else 0.96,
        )
    for i in range(1, 1201):
        joined = (
            date(2023, 1, 1) + timedelta(days=r.randrange(365))
            if i <= 950
            else date(2025, 1, 1) + timedelta(days=r.randrange(365))
        )
        add(
            "customers",
            name=f"Demo Customer {i:04}",
            segment_id=1 if i <= 160 else 3 if i % 7 == 0 else 2,
            joined=joined,
        )
    for i in range(1, 121):
        cat = (i - 1) % 5
        low, high = [
            (12000, 65000),
            (1500, 16000),
            (800, 7000),
            (400, 5000),
            (1500, 18000),
        ][cat]
        price = r.randrange(low, high) * 100
        cost = price * (92 if i % 11 == 0 else r.randrange(48, 67)) // 100
        add(
            "products",
            name=f'{["Nova Audio","Aura Home","Prime Apparel","Core Care","Flex Fitness"][cat]} {i:03}',
            category_id=cat + 1,
            supplier_id=1 + (i - 1) % 24,
            price=price / 100,
            cost=cost / 100,
        )
        risk = i % 8 == 0 or i % 13 == 0
        satisfaction = round(r.uniform(2.3, 4.5) if risk else r.uniform(6, 9.5), 2)
        salary = r.randrange(26000, 60000) * 100
        exited = risk and i % 3 != 0
        add(
            "employees",
            name=f"Demo Associate {i:03}",
            department_id=1 + (i - 1) % 5,
            branch_id=1 + ((i - 1) // 5) % 5,
            salary=salary / 100,
            satisfaction=satisfaction,
            overtime=round(r.uniform(22, 38) if risk else r.uniform(2, 14), 2),
            left_company=exited,
        )
    for dep in range(1, 6):
        add(
            "teams",
            name=[
                "Commercial Growth",
                "Financial Planning",
                "People Experience",
                "Demand Generation",
                "Fulfillment",
            ][dep - 1],
            department_id=dep,
            branch_id=1,
            leader_id=dep,
        )
    for e in data["employees"]:
        hire = (
            date(2022, 1, 1) + timedelta(days=r.randrange(600))
            if e["id"] <= 100
            else date(2024, 4, 1) + timedelta(days=r.randrange(500))
        )
        exit_date = (
            date(2025, 5, 1) + timedelta(days=r.randrange(390))
            if e["left_company"]
            else None
        )
        add(
            "employee_employment",
            employee_id=e["id"],
            team_id=e["department_id"],
            hire_date=hire,
            exit_date=exit_date,
            exit_reason="Voluntary resignation" if exit_date else "Active",
            monthly_salary_cents=cents(e["salary"]),
        )
    for b in data["branches"]:
        add("warehouses", branch_id=b["id"], name=b["name"] + " Fulfillment Hub")
    campaigns_by_month = {}
    for m in months:
        campaigns = []
        for channel in ["Search", "Social", "Email", "Affiliate"]:
            budget = r.randrange(50000, 220000) * 100
            c = add(
                "marketing_campaigns",
                name=f"{m:%b %Y} {channel} Growth",
                channel=channel,
                spend=budget / 100,
                attributed_revenue=0.0,
                conversions=0,
            )
            exp = expense(m, "Marketing", budget)
            add(
                "campaign_periods",
                campaign_id=c["id"],
                start_date=m,
                end_date=month_end(m),
                expense_id=exp,
            )
            campaigns.append(c)
        campaigns_by_month[m] = campaigns
    catalog = data["products"]
    weights = [0.1 if p["id"] % 13 == 0 else 3 if p["id"] <= 20 else 1 for p in catalog]
    calendar = list(days(START, END))
    weights_days = [
        (1 + 0.18 * (d.year - 2024))
        * (1.7 if d.month in [10, 11, 12] else 0.9 if d.month in [2, 3] else 1)
        * (1.12 if d.weekday() >= 5 else 1)
        for d in calendar
    ]
    dates = sorted([START, END, *r.choices(calendar, weights=weights_days, k=11998)])
    customer_pool = {}
    attributed = defaultdict(lambda: [0, 0])
    web = defaultdict(lambda: [0, 0])
    for oid, d in enumerate(dates, 1):
        if d not in customer_pool:
            pool = [
                c["id"]
                for c in data["customers"]
                if c["joined"] <= d
                and not (c["segment_id"] == 3 and d >= date(2026, 1, 1))
            ]
            customer_pool[d] = (pool, [5 if c <= 160 else 1 for c in pool])
        pool, cweights = customer_pool[d]
        cid = r.choices(pool, weights=cweights, k=1)[0]
        channel = r.choices(
            ["Online", "Retail", "Marketplace"], weights=[0.55, 0.3, 0.15], k=1
        )[0]
        branch = r.choices(range(1, 6), weights=[0.3, 0.24, 0.18, 0.16, 0.12], k=1)[0]
        add("orders", customer_id=cid, branch_id=branch, date=d, channel=channel)
        selection = {}
        n = r.randint(2, 4)
        while len(selection) < n:
            p = r.choices(catalog, weights=weights, k=1)[0]
            selection[p["id"]] = p
        total = cost = 0
        for p in selection.values():
            qty = r.choices(
                [1, 2, 3, 4],
                weights=(
                    [0.55, 0.3, 0.1, 0.05] if cid <= 160 else [0.8, 0.15, 0.04, 0.01]
                ),
                k=1,
            )[0]
            discount = r.choice(
                [0, 0, 3, 5, 8] if d.month in [10, 11, 12] else [0, 0, 0, 2, 3]
            )
            unit_price = cents(p["price"]) * (100 - discount) // 100
            unit_cost = cents(p["cost"])
            add(
                "order_items",
                order_id=oid,
                product_id=p["id"],
                quantity=qty,
                unit_price=unit_price / 100,
                unit_cost=unit_cost / 100,
            )
            total += qty * unit_price
            cost += qty * unit_cost
        campaign = None
        if channel != "Retail" and r.random() < 0.72:
            campaign = r.choices(
                campaigns_by_month[month_start(d)], weights=[4, 1, 3, 2], k=1
            )[0]
            attributed[(campaign["id"], d)][0] += 1
            attributed[(campaign["id"], d)][1] += total
            campaign["conversions"] += 1
            campaign["attributed_revenue"] = round(
                campaign["attributed_revenue"] + total / 100, 2
            )
        add(
            "sales",
            order_id=oid,
            date=d,
            total_cents=total,
            cost_cents=cost,
            campaign_id=campaign["id"] if campaign else None,
        )
        add("revenues", sale_id=oid, date=d, amount_cents=total)
        if channel == "Online":
            web[d][0] += 1
            web[d][1] += total
        if channel != "Retail":
            supplier = min(
                (data["suppliers"][p["supplier_id"] - 1] for p in selection.values()),
                key=lambda x: x["on_time_rate"],
            )
            delivery_days = (
                r.randint(2, 4)
                if r.random() < supplier["on_time_rate"]
                else r.randint(6, 11)
            )
            delivered = d + timedelta(days=delivery_days)
            if delivered <= END:
                s = add(
                    "shipments",
                    order_id=oid,
                    supplier_id=supplier["id"],
                    delivery_days=delivery_days,
                    on_time=delivery_days <= 4,
                )
                distance = r.randint(30, 1200)
                shipping = 6500 + distance * 12
                exp = expense(d, "Logistics", shipping)
                add(
                    "logistics",
                    shipment_id=s["id"],
                    warehouse_id=branch,
                    dispatch_date=d,
                    promised_date=d + timedelta(days=4),
                    delivery_date=delivered,
                    distance_km=distance,
                    carrier=["Nexora Express", "Demo Freight"][oid % 2],
                    cost_cents=shipping,
                    expense_id=exp,
                )
    # Sales issues and pre-planned procurement create a complete stock ledger.
    stock = {}
    for p in catalog:
        for w in range(1, 6):
            opening = 100 if p["id"] % 13 == 0 else 22
            stock[(p["id"], w)] = opening
            add(
                "inventory_movements",
                product_id=p["id"],
                warehouse_id=w,
                date=START,
                kind="opening",
                quantity_delta=opening,
                unit_cost_cents=cents(p["cost"]),
                order_item_id=None,
                receipt_id=None,
            )
    for item in data["order_items"]:
        o = data["orders"][item["order_id"] - 1]
        p = catalog[item["product_id"] - 1]
        key = (p["id"], o["branch_id"])
        d = o["date"]
        unit_cost = cents(p["cost"])
        if stock[key] < item["quantity"] + 8:
            supplier = data["suppliers"][p["supplier_id"] - 1]
            lead = 5 if r.random() < supplier["on_time_rate"] else r.randint(8, 14)
            # Plan backwards from demand: fixture procurement is anticipatory, not a stockout simulator.
            received = d
            ordered = received - timedelta(days=lead)
            quantity = 55
            receipt = add(
                "purchase_receipts",
                supplier_id=supplier["id"],
                product_id=p["id"],
                warehouse_id=o["branch_id"],
                ordered_date=ordered,
                promised_date=ordered + timedelta(days=5),
                received_date=received,
                quantity=quantity,
                unit_cost_cents=unit_cost,
                on_time=lead <= 5,
                defect_units=0,
            )
            add(
                "inventory_movements",
                product_id=p["id"],
                warehouse_id=o["branch_id"],
                date=d,
                kind="receipt",
                quantity_delta=quantity,
                unit_cost_cents=unit_cost,
                order_item_id=None,
                receipt_id=receipt["id"],
            )
            stock[key] += quantity
        add(
            "inventory_movements",
            product_id=p["id"],
            warehouse_id=o["branch_id"],
            date=d,
            kind="sale",
            quantity_delta=-item["quantity"],
            unit_cost_cents=unit_cost,
            order_item_id=item["id"],
            receipt_id=None,
        )
        stock[key] -= item["quantity"]
    for (pid, w), quantity in stock.items():
        add(
            "inventory",
            product_id=pid,
            warehouse_id=w,
            stock=quantity,
            reorder_point=12,
        )
    movements = sorted(data["inventory_movements"], key=lambda x: (x["date"], x["id"]))
    balances = defaultdict(int)
    position = 0
    for m in months:
        while position < len(movements) and movements[position]["date"] <= month_end(m):
            v = movements[position]
            balances[(v["product_id"], v["warehouse_id"])] += v["quantity_delta"]
            position += 1
        for (pid, w), qty in sorted(balances.items()):
            add(
                "inventory_snapshots",
                product_id=pid,
                warehouse_id=w,
                month=m,
                stock=qty,
                value_cents=qty * cents(catalog[pid - 1]["cost"]),
            )
    performance = defaultdict(list)
    for receipt in data["purchase_receipts"]:
        performance[
            (receipt["supplier_id"], month_start(receipt["received_date"]))
        ].append(receipt)
    for (supplier, m), receipts in sorted(performance.items()):
        add(
            "supplier_performance",
            supplier_id=supplier,
            month=m,
            deliveries=len(receipts),
            on_time_deliveries=sum(x["on_time"] for x in receipts),
            received_units=sum(x["quantity"] for x in receipts),
            defect_units=0,
            average_lead_days=round(
                sum((x["received_date"] - x["ordered_date"]).days for x in receipts)
                / len(receipts),
                4,
            ),
        )
    for c in data["marketing_campaigns"]:
        period = data["campaign_periods"][c["id"] - 1]
        n = (period["end_date"] - period["start_date"]).days + 1
        budget = cents(c["spend"])
        base, remainder = divmod(budget, n)
        for ix, d in enumerate(days(period["start_date"], period["end_date"])):
            conversions, revenue = attributed[(c["id"], d)]
            clicks = max(conversions, r.randint(25, 160) + conversions * 10)
            add(
                "digital_campaign_metrics",
                campaign_id=c["id"],
                date=d,
                impressions=clicks * r.randint(14, 45),
                clicks=clicks,
                conversions=conversions,
                spend_cents=base + (ix < remainder),
                revenue_cents=revenue,
            )
    for d in calendar:
        orders, revenue = web[d]
        sessions = max(orders * 15, r.randint(130, 450))
        add(
            "website_metrics",
            date=d,
            sessions=sessions,
            pageviews=sessions * r.randint(2, 5),
            bounced_sessions=int(sessions * r.uniform(0.25, 0.55)),
            orders=orders,
            revenue_cents=revenue,
        )
    # Employment-scoped temporal facts; no observations after a recorded exit.
    team_months = defaultdict(list)
    for e, employment in zip(data["employees"], data["employee_employment"]):
        active_start = max(START, employment["hire_date"])
        active_end = min(END, employment["exit_date"] or END)
        for d in days(active_start, active_end):
            if d.weekday() >= 5:
                continue
            status = r.choices(
                ["Present", "Leave", "Absent"],
                weights=(
                    [0.94, 0.04, 0.02] if e["satisfaction"] >= 5 else [0.86, 0.07, 0.07]
                ),
                k=1,
            )[0]
            overtime = (
                round(max(0, r.gauss(e["overtime"] / 22, 0.2)), 2)
                if status == "Present"
                else 0
            )
            add(
                "employee_attendance",
                employee_id=e["id"],
                date=d,
                status=status,
                hours=8.0 if status == "Present" else 0.0,
                overtime_hours=overtime,
            )
        for m in months:
            first = max(m, active_start)
            last = min(month_end(m), active_end)
            if first > last:
                continue
            paid_days = (last - first).days + 1
            amount = round(
                employment["monthly_salary_cents"]
                * paid_days
                / monthrange(m.year, m.month)[1]
            )
            exp = expense(month_end(m), "Payroll", amount)
            add(
                "payroll",
                employee_id=e["id"],
                month=m,
                paid_days=paid_days,
                gross_cents=amount,
                expense_id=exp,
            )
            satisfaction = round(max(1, min(10, r.gauss(e["satisfaction"], 0.5))), 2)
            score = round(
                max(1, min(5, 2 + satisfaction * 0.26 + r.uniform(-0.3, 0.3))), 2
            )
            add(
                "employee_performance",
                employee_id=e["id"],
                month=m,
                score=score,
                goals_assigned=10,
                goals_completed=min(10, round(score * 2)),
            )
            add(
                "employee_satisfaction",
                employee_id=e["id"],
                month=m,
                score=satisfaction,
                workload_score=round(min(10, 3 + e["overtime"] / 6), 2),
            )
            team_months[(employment["team_id"], m)].append((score, satisfaction))
            training_date = m.replace(day=15)
            if m.month % 3 == e["id"] % 3 and first <= training_date <= last:
                training_cost = r.randrange(800, 2000) * 100
                exp = expense(training_date, "Training", training_cost)
                add(
                    "employee_training",
                    employee_id=e["id"],
                    date=training_date,
                    course=[
                        "Customer Experience",
                        "Data Literacy",
                        "Operational Excellence",
                    ][e["id"] % 3],
                    hours=4,
                    cost_cents=training_cost,
                    assessment_score=round(min(100, score * 18 + r.uniform(0, 10)), 1),
                    expense_id=exp,
                )
    for (team, m), values in sorted(team_months.items()):
        add(
            "team_performance",
            team_id=team,
            month=m,
            active_members=len(values),
            average_score=round(sum(x[0] for x in values) / len(values), 4),
            average_satisfaction=round(sum(x[1] for x in values) / len(values), 4),
        )
    for m in months:
        for b in data["branches"]:
            expense(m, "Rent", 15000000 + (b["id"] * 2000000))
        expense(month_end(m), "Technology", 22000000)
        for dep in data["departments"]:
            payroll_budget = sum(
                cents(e["salary"])
                for e in data["employees"]
                if e["department_id"] == dep["id"]
            )
            add(
                "budgets",
                department_id=dep["id"],
                month=m,
                category="Payroll",
                amount_cents=round(payroll_budget * 1.05),
            )
        for dep, category, amount in [
            (4, "Marketing", 70000000),
            (5, "Logistics", 14000000),
            (5, "Rent", 110000000),
            (2, "Technology", 25000000),
            (3, "Training", 6500000),
        ]:
            add(
                "budgets",
                department_id=dep,
                month=m,
                category=category,
                amount_cents=amount,
            )
    # Cash follows settlement timing. Unsettled facts remain AR/AP at the cutoff.
    add(
        "financial_transactions",
        date=START,
        kind="opening_cash",
        amount_cents=25000000000,
        revenue_id=None,
        expense_id=None,
        receipt_id=None,
    )
    for rev in data["revenues"]:
        o = data["orders"][rev["sale_id"] - 1]
        settled = rev["date"] + timedelta(
            days={"Retail": 0, "Online": 2, "Marketplace": 14}[o["channel"]]
        )
        if settled <= END:
            add(
                "financial_transactions",
                date=settled,
                kind="customer_receipt",
                amount_cents=rev["amount_cents"],
                revenue_id=rev["id"],
                expense_id=None,
                receipt_id=None,
            )
    for exp in data["expenses"]:
        settled = exp["date"] + timedelta(days=5 if exp["category"] == "Payroll" else 7)
        if settled <= END:
            add(
                "financial_transactions",
                date=settled,
                kind="expense_payment",
                amount_cents=-cents(exp["amount"]),
                revenue_id=None,
                expense_id=exp["id"],
                receipt_id=None,
            )
    for receipt in data["purchase_receipts"]:
        settled = receipt["received_date"] + timedelta(days=30)
        if settled <= END:
            add(
                "financial_transactions",
                date=settled,
                kind="supplier_payment",
                amount_cents=-receipt["quantity"] * receipt["unit_cost_cents"],
                revenue_id=None,
                expense_id=None,
                receipt_id=receipt["id"],
            )
    for m in months:
        for title in [
            "Tax reconciliation review",
            "Access control review",
            "Safety audit",
        ]:
            add(
                "compliance_records",
                title=f"{title} {m:%Y-%m}",
                due_date=month_end(m),
                status="Open" if m == months[-1] else "Complete",
            )
    for supplier in data["suppliers"]:
        for year in [2024, 2025, 2026]:
            compliance = add(
                "compliance_records",
                title=f"Supplier {supplier['id']:02} agreement {year}",
                due_date=date(year, 12, 31),
                status="Open" if year == 2026 else "Complete",
            )
            add(
                "contracts",
                supplier_id=supplier["id"],
                title=f"Synthetic supplier agreement {supplier['id']:02}/{year}",
                start_date=date(year, 1, 1),
                end_date=date(year, 12, 31),
                value_cents=100000000 + supplier["id"] * 5000000,
                payment_terms_days=30,
                compliance_id=compliance["id"],
            )
    for dep in data["departments"]:
        for topic in ["Operating procedure", "KPI definitions", "Risk review"]:
            add(
                "knowledge_documents",
                title=f"{dep['name']} / {topic}",
                content=f"Synthetic Nexora {dep['name']} knowledge note. Review source facts before making decisions. Sales are recognized at order date; cash follows settlement dates. All amounts exclude tax. Escalate overdue controls to the department owner.",
                owner_id=1,
            )
    return dict(data)


def export(data, output, seed):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for table, rows in data.items():
        if not rows:
            continue
        with (output / (table + ".csv")).open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    manifest = {
        "version": VERSION,
        "seed": seed,
        "start": str(START),
        "end": str(END),
        "fingerprint": fingerprint(data),
        "counts": {k: len(v) for k, v in data.items()},
        "money": "Legacy amount fields are INR; *_cents fields are integer paise. Empty nullable CSV cells mean NULL.",
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=360)
    parser.add_argument("--output", default="data/generated")
    args = parser.parse_args()
    manifest = export(generate(args.seed), args.output, args.seed)
    print(json.dumps(manifest, indent=2))
