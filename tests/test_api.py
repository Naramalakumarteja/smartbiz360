import os
import pytest
from sqlalchemy import select, func
from backend.app.db import SessionLocal
from backend.app.models import Customer, Employee, Product, OrderItem, Order
from database.seed import seed


def test_health_and_seed_scale(client):
    assert client.get("/api/health").json()["orders"] == 12000
    with SessionLocal() as db:
        for model, target in [
            (Customer, 1200),
            (Employee, 120),
            (Product, 120),
            (OrderItem, 24000),
        ]:
            assert db.scalar(select(func.count(model.id))) >= target
        assert (
            db.scalar(select(func.max(Order.date)))
            - db.scalar(select(func.min(Order.date)))
        ).days >= 730
    seed()
    assert client.get("/api/health").json()["orders"] == 12000


def test_authentication(client):
    assert client.get("/api/dashboard").status_code in [401, 403]
    assert (
        client.post(
            "/api/auth/login", json={"email": "admin@nexora.demo", "password": "wrong"}
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/dashboard", headers={"Authorization": "Bearer invalid"}
        ).status_code
        == 401
    )


def test_role_access(client):
    r = client.post(
        "/api/auth/login",
        json={
            "email": "hr_manager@nexora.demo",
            "password": os.environ["SEED_PASSWORD"],
        },
    )
    headers = {"Authorization": "Bearer " + r.json()["access_token"]}
    assert client.get("/api/modules/hr", headers=headers).status_code == 200
    for endpoint in [
        "/api/modules/finance",
        "/api/reports/csv",
        "/api/users",
        "/api/forecasting",
    ]:
        assert client.get(endpoint, headers=headers).status_code == 403


def test_accounting_reconciles(client, auth):
    s = client.get("/api/dashboard", headers=auth).json()
    assert s["revenue"] == pytest.approx(sum(r["revenue"] for r in s["trend"]), abs=0.1)
    assert s["net_profit"] == pytest.approx(s["gross_profit"] - s["expenses"], abs=0.02)
    assert 0 <= s["health_score"] <= 100
    assert len(s["health_factors"]) == 4


def test_date_filters_and_empty_state(client, auth):
    assert (
        client.get(
            "/api/dashboard?start=2026-01-01&end=2024-01-01", headers=auth
        ).status_code
        == 422
    )
    s = client.get(
        "/api/dashboard?start=2030-01-01&end=2030-12-31", headers=auth
    ).json()
    assert s["revenue"] == 0 and s["trend"] == []
    f = client.get(
        "/api/dashboard?start=2024-01-01&end=2024-01-31", headers=auth
    ).json()
    assert len(f["trend"]) == 1 and 0 < f["orders"] < 12000


def test_scenario_math_and_persistence(client, auth):
    baseline = client.get("/api/dashboard", headers=auth).json()
    s = client.post(
        "/api/simulations", headers=auth, json={"name": "No changes"}
    ).json()
    assert s["projected_profit"] == pytest.approx(baseline["net_profit"], abs=0.01)
    assert s["profit_change"] == 0
    changed = client.post(
        "/api/simulations", headers=auth, json={"name": "Price +10", "price_change": 10}
    ).json()
    assert changed["profit_change"] == pytest.approx(
        baseline["revenue"] * 0.1, abs=0.02
    )
    assert len(client.get("/api/simulations", headers=auth).json()) >= 2
    assert (
        client.post(
            "/api/simulations",
            headers=auth,
            json={"name": "Invalid", "price_change": 1000},
        ).status_code
        == 422
    )


@pytest.mark.parametrize(
    "fmt,magic", [("csv", b"month"), ("xlsx", b"PK"), ("pdf", b"%PDF")]
)
def test_exports(client, auth, fmt, magic):
    r = client.get("/api/reports/" + fmt, headers=auth)
    assert r.status_code == 200 and r.content.startswith(magic)
    assert "attachment" in r.headers["content-disposition"]


def test_forecast_and_copilot(client, auth):
    f = client.get("/api/forecasting", headers=auth).json()
    assert len(f["points"]) == 6 and f["holdout_mae"] >= 0
    a = client.post(
        "/api/copilot", headers=auth, json={"question": "What is our profit margin?"}
    ).json()
    assert a["external_ai"] is False and "INR" in a["answer"]


def test_document_and_notification(client, auth):
    assert (
        client.post(
            "/api/knowledge",
            headers=auth,
            json={
                "title": "Decision notes",
                "content": "Review margins before pricing changes.",
            },
        ).status_code
        == 200
    )
    rows = client.get("/api/modules/knowledge", headers=auth).json()["rows"]
    assert any(r["title"] == "Decision notes" for r in rows)
    n = client.get("/api/notifications", headers=auth).json()[0]
    assert client.patch("/api/notifications/" + str(n["id"]), headers=auth).json()[
        "read"
    ]


@pytest.mark.parametrize(
    "module",
    [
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
    ],
)
def test_module_routes(client, auth, module):
    r = client.get("/api/modules/" + module, headers=auth)
    assert r.status_code == 200 and len(r.json()["rows"]) > 0
