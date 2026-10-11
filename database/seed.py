"""Transactional deterministic seeding. Run `python -m database.seed` at repo root."""

import argparse
from sqlalchemy import select, func, insert, text
from sqlalchemy.orm import Session
from backend.app.db import Base, SessionLocal
from backend.app.models import Role, User, Order, Notification
from backend.app.auth import passwords, PERMISSIONS
from backend.app.config import settings
from database.generate import generate, fingerprint, VERSION, START, END


def seed(seed_value=360, connection=None):
    with Session(bind=connection) if connection is not None else SessionLocal() as db:
        runs = Base.metadata.tables["seed_runs"]
        if db.scalar(select(func.count(Order.id))):
            record = db.execute(select(runs)).mappings().first()
            if (
                not record
                or record["version"] != VERSION
                or record["seed"] != seed_value
            ):
                raise RuntimeError(
                    "Existing dataset differs from requested seed. Back it up and run python -m database.reset --confirm-synthetic-reset --seed "
                    + str(seed_value)
                )
            from database.quality import validate_database

            report = validate_database(db)
            if not report["passed"]:
                raise RuntimeError(
                    "Existing dataset failed quality checks: " + str(report["failures"])
                )
            return report
        occupied = [
            t.name
            for t in Base.metadata.sorted_tables
            if t.name != "seed_runs" and db.scalar(select(func.count()).select_from(t))
        ]
        if occupied:
            raise RuntimeError(
                "Refusing to mix seed data with a partial database: "
                + ", ".join(occupied)
            )
        for i, name in enumerate(PERMISSIONS, 1):
            db.execute(insert(Role), [{"id": i, "name": name}])
            db.execute(
                insert(User),
                [
                    {
                        "id": i,
                        "email": name.lower() + "@nexora.demo",
                        "password_hash": passwords.hash(settings.seed_password),
                        "role_id": i,
                    }
                ],
            )
        data = generate(seed_value)
        for table in Base.metadata.sorted_tables:
            rows = data.get(table.name, [])
            for start in range(0, len(rows), 2000):
                db.execute(table.insert(), rows[start : start + 2000])
        db.execute(
            insert(Notification),
            [
                {
                    "id": 1,
                    "user_id": 1,
                    "message": "Enterprise dataset loaded and reconciled. Review supplier delays, inventory ageing, and campaign contribution.",
                    "read": False,
                }
            ],
        )
        db.execute(
            runs.insert(),
            {
                "id": 1,
                "version": VERSION,
                "seed": seed_value,
                "start_date": START,
                "end_date": END,
                "fingerprint": fingerprint(data),
                "row_count": sum(len(v) for v in data.values()),
            },
        )
        from database.business_seed import seed_business
        seed_business(db)
        if db.bind.dialect.name == "postgresql":
            for table in Base.metadata.sorted_tables:
                seq = db.scalar(
                    text("SELECT pg_get_serial_sequence(:name, :column)"),
                    {"name": table.name, "column": "id"},
                )
                if seq:
                    next_id = (db.scalar(select(func.max(table.c.id))) or 0) + 1
                    db.execute(
                        text("SELECT setval(CAST(:seq AS regclass), :value, false)"),
                        {"seq": seq, "value": next_id},
                    )
        from database.quality import validate_database

        report = validate_database(db)
        if not report["passed"]:
            raise RuntimeError("Seed rolled back: " + str(report["failures"]))
        db.commit()
        return report


if __name__ == "__main__":
    import json

    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=360)
    print(json.dumps(seed(p.parse_args().seed), indent=2, default=str))
