import pytest
from analytics.modules import MODULES


@pytest.mark.parametrize("module", MODULES)
def test_every_business_route(client, auth, module):
    response = client.get(f"/api/business/{module}/dashboard", headers=auth)
    assert response.status_code == 200, response.text
    result = response.json()
    assert len(result["kpis"]) >= 5 and len(result["charts"]) >= 2 and result["tables"]
    assert all("data" in chart and "series" in chart for chart in result["charts"])
    assert any(t["rows"] for t in result["tables"])
    exported = client.get(f"/api/business/{module}/export/csv", headers=auth)
    assert exported.status_code == 200 and len(exported.content) > 10


@pytest.mark.parametrize("module", MODULES)
def test_every_business_route_empty_period(client, auth, module):
    response = client.get(
        f"/api/business/{module}/dashboard?start=2020-01-01&end=2020-01-31",
        headers=auth,
    )
    assert response.status_code == 200, response.text
    assert "NaN" not in response.text


def test_business_calculations_and_filters(client, auth):
    data = client.get("/api/business/sales/dashboard", headers=auth).json()
    sales = {k["label"]: k["value"] for k in data["kpis"]}
    baseline = client.get("/api/dashboard", headers=auth).json()
    assert sales["Revenue"] == pytest.approx(baseline["revenue"], abs=0.01)
    assert sales["Orders"] == 12000
    part = client.get(
        "/api/business/sales/dashboard?branch=1&category=1&channel=Online&start=2025-01-01&end=2025-12-31",
        headers=auth,
    ).json()
    assert 0 < part["kpis"][0]["value"] < sales["Revenue"]
    assert all(
        r["branch"] == "Bengaluru" and r["channel"] == "Online"
        for r in part["tables"][1]["rows"]
    )
    assert (
        client.get(
            "/api/business/sales/dashboard?start=2026-01-01&end=2024-01-01",
            headers=auth,
        ).status_code
        == 422
    )
    assert (
        client.get("/api/business/nonsense/dashboard", headers=auth).status_code == 404
    )
    assert client.get("/api/business/hr/dashboard").status_code in [401, 403]


def test_workflow_create_edit_and_read(client, auth):
    strategy = {
        "kind": "Objective",
        "title": "Test strategic objective",
        "description": "Validate persisted management workflow",
        "owner_id": 1,
        "perspective": "Financial",
        "target": 15,
        "progress": 25,
        "status": "In progress",
        "due_date": "2026-06-30",
    }
    created = client.post("/api/business/strategy/records", headers=auth, json=strategy)
    assert created.status_code == 200, created.text
    id = created.json()["id"]
    strategy["progress"] = 50
    assert (
        client.put(
            f"/api/business/strategy/records/{id}", headers=auth, json=strategy
        ).status_code
        == 200
    )
    records = client.get("/api/business/strategy/dashboard", headers=auth).json()[
        "tables"
    ][3]["rows"]
    assert any(r["id"] == id and r["progress"] == 50 for r in records)
    strategy["progress"] = 101
    assert (
        client.put(
            f"/api/business/strategy/records/{id}", headers=auth, json=strategy
        ).status_code
        == 422
    )
    doc = {
        "title": "Test FAQ record",
        "content": "This record verifies searchable persistent knowledge.",
        "category": "QA",
        "document_type": "FAQ",
        "tags": "quality",
        "updated_on": "2026-06-30",
    }
    response = client.post("/api/business/knowledge/records", headers=auth, json=doc)
    assert response.status_code == 200, response.text
    doc["content"] = "Updated persistent answer and best-practice information."
    assert (
        client.put(
            "/api/business/knowledge/records/" + str(response.json()["id"]),
            headers=auth,
            json=doc,
        ).status_code
        == 200
    )
    control = {
        "title": "Test business control",
        "due_date": "2026-06-01",
        "status": "Open",
        "owner_id": 1,
        "risk": "High",
        "notes": "Business tracking only",
        "reminder_days": 30,
    }
    response = client.post(
        "/api/business/compliance/records", headers=auth, json=control
    )
    assert response.status_code == 200, response.text
    id = response.json()["id"]
    alerts = client.get("/api/business/compliance/dashboard", headers=auth).json()[
        "tables"
    ][1]["rows"]
    assert any(r["id"] == id and r["alert"] == "Overdue" for r in alerts)
    control["status"] = "Complete"
    assert (
        client.put(
            f"/api/business/compliance/records/{id}", headers=auth, json=control
        ).status_code
        == 200
    )


@pytest.mark.parametrize("format,magic", [("xlsx", b"PK"), ("pdf", b"%PDF")])
def test_module_rich_exports(client, auth, format, magic):
    response = client.get("/api/business/finance/export/" + format, headers=auth)
    assert response.status_code == 200, response.text[:200]
    assert response.content.startswith(magic)
