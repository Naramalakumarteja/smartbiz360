"""Data-contract, financial lineage, reproducibility and reset regression tests."""

import pytest
from sqlalchemy import select, insert, update, create_engine
from sqlalchemy.exc import IntegrityError
from backend.app.db import Base, SessionLocal
from database.generate import generate, fingerprint
from database.quality import OPERATIONAL_TABLES, validate_database, validate
from analytics.enterprise import rfm, campaign_roi, cash_flow


@pytest.fixture(scope="module")
def snapshot(client):
    with SessionLocal() as db:
        return {
            t.name: [dict(r) for r in db.execute(select(t).order_by(t.c.id)).mappings()]
            for t in Base.metadata.sorted_tables
            if t.name not in OPERATIONAL_TABLES
        }


def test_full_data_contracts(snapshot):
    report = validate(snapshot)
    assert report["passed"], report["failures"]
    assert report["checks"] > 300000
    assert report["counts"]["employee_attendance"] > 60000
    assert report["counts"]["inventory_snapshots"] == 18000
    assert report["metrics"]["total_revenue"] - report["metrics"][
        "cost_of_goods_sold"
    ] - report["metrics"]["total_expenses"] == pytest.approx(
        report["metrics"]["net_profit"], abs=0.01
    )


def test_deterministic_generation_and_seed_fingerprint(snapshot):
    first = generate(360)
    second = generate(360)
    assert (
        fingerprint(first)
        == fingerprint(second)
        == snapshot["seed_runs"][0]["fingerprint"]
    )
    # Seeded business tables round-trip through the database without altering money or dates.
    for table in [
        "orders",
        "order_items",
        "sales",
        "revenues",
        "financial_transactions",
        "inventory_movements",
        "payroll",
    ]:
        assert first[table] == snapshot[table]
    assert fingerprint(generate(361)) != fingerprint(first)


@pytest.mark.parametrize(
    "table,column,delta,message",
    [
        ("sales", "total_cents", 1, "item totals"),
        ("revenues", "amount_cents", 1, "revenue mismatch"),
        ("inventory", "stock", 1, "Closing stock"),
        ("digital_campaign_metrics", "revenue_cents", 1, "Digital attribution"),
        ("payroll", "gross_cents", 1, "Payroll"),
        ("financial_transactions", "amount_cents", 1, "cash-flow bridge"),
    ],
)
def test_corruption_is_detected(snapshot, table, column, delta, message):
    damaged = dict(snapshot)
    damaged[table] = [dict(x) for x in snapshot[table]]
    # For cash corruption use a payment, not the opening equity balance.
    index = 1 if table == "financial_transactions" else 0
    damaged[table][index][column] += delta
    report = validate(damaged)
    assert not report["passed"]
    assert any(message in failure for failure in report["failures"])


def test_null_duplicate_orphan_detection(snapshot):
    for mutate, expected in [
        ("null", "NULL"),
        ("duplicate", "duplicate"),
        ("orphan", "orphan"),
    ]:
        damaged = dict(snapshot)
        damaged["sales"] = [dict(x) for x in snapshot["sales"]]
        if mutate == "null":
            damaged["sales"][0]["total_cents"] = None
        elif mutate == "duplicate":
            damaged["sales"].append(dict(damaged["sales"][0]))
        else:
            damaged["sales"][0]["order_id"] = 99999999
        report = validate(damaged)
        assert not report["passed"] and any(expected in x for x in report["failures"])


def test_database_constraints(client):
    table = Base.metadata.tables["sales"]
    with SessionLocal() as db:
        original = dict(db.execute(select(table).limit(1)).mappings().one())
    for change in [{"id": 999999}, {"id": 999999, "order_id": 999999}]:
        with SessionLocal() as db:
            with pytest.raises(IntegrityError):
                db.execute(insert(table), {**original, **change})
                db.commit()
            db.rollback()
    with SessionLocal() as db:
        with pytest.raises(IntegrityError):
            db.execute(
                update(table).where(table.c.id == original["id"]).values(total_cents=-1)
            )
        db.rollback()


def test_rfm_marketing_and_cash_read_models(client, snapshot):
    report = validate(snapshot)
    with SessionLocal() as db:
        customers = rfm(db)
        campaigns = campaign_roi(db)
        cash = cash_flow(db)
    assert len(customers) == 1200
    assert sum(c["monetary_value"] for c in customers) == pytest.approx(
        report["metrics"]["total_revenue"], abs=0.01
    )
    assert sum(c["frequency"] for c in customers) == 12000
    assert all(c["recency_days"] is None or c["recency_days"] >= 0 for c in customers)
    assert len(campaigns) == 120 and len(cash) == 30
    assert cash[-1]["closing_cash"] == pytest.approx(
        report["metrics"]["closing_cash"], abs=0.01
    )
    assert sum(m["net_cash_flow"] for m in cash) == pytest.approx(
        report["metrics"]["operating_cash_flow"], abs=0.01
    )
    assert any(c["contribution_roi_percent"] < 0 for c in campaigns)


def test_deliberate_business_patterns(snapshot):
    report = validate(snapshot)
    assert (
        report["supplier_on_time_percent"]["reliable"]
        > report["supplier_on_time_percent"]["at_risk"] + 20
    )
    employees = snapshot["employees"]
    leavers = [e for e in employees if e["left_company"]]
    stayers = [e for e in employees if not e["left_company"]]
    assert sum(e["satisfaction"] for e in leavers) / len(leavers) < sum(
        e["satisfaction"] for e in stayers
    ) / len(stayers)
    assert any(p["cost"] / p["price"] > 0.9 for p in snapshot["products"])
    assert any(p["cost"] / p["price"] < 0.6 for p in snapshot["products"])


def test_failed_reset_rolls_back_and_backs_up(tmp_path, monkeypatch):
    import database.reset as reset_module

    test_engine = create_engine("sqlite:///" + str(tmp_path / "reset-test.db"))
    Base.metadata.create_all(test_engine)
    with test_engine.begin() as connection:
        connection.execute(
            Base.metadata.tables["categories"].insert(),
            {"id": 1, "name": "Keep on failure"},
        )
    monkeypatch.setattr(reset_module, "engine", test_engine)

    def fail(*args, **kwargs):
        raise RuntimeError("Injected generator failure")

    monkeypatch.setattr(reset_module, "seed", fail)
    with pytest.raises(RuntimeError, match="rolled back"):
        reset_module.reset(backup_dir=tmp_path / "backups")
    with test_engine.connect() as connection:
        assert (
            connection.scalar(select(Base.metadata.tables["categories"].c.name))
            == "Keep on failure"
        )
    assert len(list((tmp_path / "backups").glob("*.sqlite"))) == 1
    test_engine.dispose()


def test_admin_quality_endpoint(client, auth):
    result = client.get("/api/data/quality", headers=auth)
    assert result.status_code == 200 and result.json()["passed"]
