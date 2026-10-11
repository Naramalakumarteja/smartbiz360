"""Supplement enterprise history with workflow fixtures and management assumptions."""

from datetime import date
from sqlalchemy import select, func
from backend.app.db import Base


def seed_business(db):
    tables = Base.metadata.tables

    def load(name):
        return [dict(r) for r in db.execute(select(tables[name])).mappings()]

    def fill(name, rows):
        if rows and not db.scalar(select(func.count()).select_from(tables[name])):
            for i, row in enumerate(rows, 1):
                row["id"] = i
            db.execute(tables[name].insert(), rows)

    fill(
        "business_assumptions",
        [
            *[
                {
                    "name": f"warehouse_capacity_{i}",
                    "value": 8 + i,
                    "unit": "orders/day",
                    "description": "Configured synthetic daily order-processing capacity; not observed production output.",
                }
                for i in range(1, 6)
            ],
            *[
                {
                    "name": f"competitor_revenue_category_{i}",
                    "value": v,
                    "unit": "INR/month",
                    "description": "Illustrative management-entered competitor benchmark for BCG; replace with validated external market evidence.",
                }
                for i, v in enumerate([13000000, 3200000, 1400000, 900000, 3600000], 1)
            ],
            {
                "name": "bcg_growth_threshold",
                "value": 10,
                "unit": "percent",
                "description": "Management threshold for high market growth proxy.",
            },
            {
                "name": "target_net_margin",
                "value": 12,
                "unit": "percent",
                "description": "Balanced scorecard financial target.",
            },
            {
                "name": "target_retention",
                "value": 60,
                "unit": "percent",
                "description": "Balanced scorecard customer target.",
            },
            {
                "name": "target_delivery",
                "value": 95,
                "unit": "percent",
                "description": "Balanced scorecard internal process target.",
            },
            {
                "name": "target_training",
                "value": 90,
                "unit": "percent",
                "description": "Balanced scorecard learning target.",
            },
        ],
    )
    fill(
        "document_metadata",
        [
            {
                "document_id": r["id"],
                "category": r["title"].split(" / ")[0],
                "document_type": (
                    "Best practice"
                    if "procedure" in r["title"]
                    else "FAQ" if "definitions" in r["title"] else "Document"
                ),
                "tags": "synthetic, management",
                "updated_on": date(2026, 6, 30),
            }
            for r in load("knowledge_documents")
        ],
    )
    fill(
        "compliance_tracking",
        [
            {
                "record_id": r["id"],
                "owner_id": 1,
                "risk": (
                    "High"
                    if "Tax" in r["title"]
                    else "Medium" if "Supplier" in r["title"] else "Low"
                ),
                "notes": "Synthetic business control; review evidence with the responsible owner.",
                "reminder_days": 30,
            }
            for r in load("compliance_records")
        ],
    )
    fill(
        "campaign_leads",
        [
            {
                "metric_id": r["id"],
                "leads": min(
                    r["clicks"],
                    r["conversions"]
                    + max(1, round((r["clicks"] - r["conversions"]) * 0.08)),
                ),
            }
            for r in load("digital_campaign_metrics")
        ],
    )
    assignments = [
        {
            "employee_id": r["employee_id"],
            "training_id": r["id"],
            "course": r["course"],
            "due_date": r["date"],
            "status": "Completed",
        }
        for r in load("employee_training")
    ]
    assignments += [
        {
            "employee_id": r["id"],
            "training_id": None,
            "course": "Data Literacy Refresher",
            "due_date": date(2026, 6, 30),
            "status": "Assigned",
        }
        for r in load("employees")
        if not r["left_company"] and r["id"] % 5 == 0
    ]
    fill("training_assignments", assignments)
    fill(
        "strategic_records",
        [
            {
                "kind": kind,
                "title": title,
                "description": desc,
                "owner_id": 1,
                "perspective": perspective,
                "target": target,
                "progress": progress,
                "status": "In progress",
                "due_date": date(2026, 12, 31),
            }
            for kind, title, desc, perspective, target, progress in [
                (
                    "Strength",
                    "Repeat-purchase customer base",
                    "Use RFM evidence to prioritize loyal customer service.",
                    "Customer",
                    60,
                    45,
                ),
                (
                    "Weakness",
                    "Slow-moving inventory",
                    "Review stock ageing and reorder policy before expanding assortment.",
                    "Internal",
                    20,
                    30,
                ),
                (
                    "Opportunity",
                    "Improve email contribution",
                    "Validate channel contribution before reallocating spend.",
                    "Financial",
                    15,
                    20,
                ),
                (
                    "Threat",
                    "Supplier delivery variation",
                    "Maintain alternative sources for delayed suppliers.",
                    "Internal",
                    95,
                    35,
                ),
                (
                    "Objective",
                    "Improve net margin",
                    "Track pre-tax margin against the financial target.",
                    "Financial",
                    12,
                    35,
                ),
                (
                    "Initiative",
                    "Supplier recovery program",
                    "Review delivery exceptions weekly with supplier owners.",
                    "Internal",
                    95,
                    40,
                ),
            ]
        ],
    )


if __name__ == "__main__":
    from backend.app.db import SessionLocal
    from backend.app import models
    from sqlalchemy import text, select, func

    with SessionLocal() as db:
        seed_business(db)
        # Standalone upgrades also insert explicit IDs; keep later form inserts safe.
        if db.bind.dialect.name == "postgresql":
            for name in (
                "strategic_records", "document_metadata", "compliance_tracking",
                "business_assumptions", "campaign_leads", "training_assignments",
            ):
                table = models.Base.metadata.tables[name]
                sequence = db.scalar(
                    text("SELECT pg_get_serial_sequence(:name, 'id')"), {"name": name}
                )
                if sequence:
                    next_id = (db.scalar(select(func.max(table.c.id))) or 0) + 1
                    db.execute(
                        text("SELECT setval(CAST(:sequence AS regclass), :next_id, false)"),
                        {"sequence": sequence, "next_id": next_id},
                    )
        db.commit()
