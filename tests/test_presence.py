from __future__ import annotations


def test_presence_requires_authentication(client):
    assert client.get("/api/presence/online").status_code == 401
    assert client.post("/api/presence/heartbeat").status_code == 401


def test_heartbeat_lists_authenticated_user(client, auth):
    heartbeat = client.post("/api/presence/heartbeat", headers=auth)
    assert heartbeat.status_code == 200
    assert heartbeat.json()["ok"] is True

    response = client.get("/api/presence/online", headers=auth)
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] >= 1
    admin = next(person for person in payload["users"] if person["email"] == "admin@nexora.demo")
    assert admin["avatar_key"] == "mint-fox"
    assert admin["has_custom_avatar"] is False


def test_avatar_preset_can_be_changed_and_reset(client, auth):
    changed = client.put(
        "/api/presence/avatar",
        headers=auth,
        json={"avatar_key": "violet-panda"},
    )
    assert changed.status_code == 200
    assert changed.json()["avatar_key"] == "violet-panda"
    assert changed.json()["has_custom_avatar"] is False

    reset = client.put(
        "/api/presence/avatar",
        headers=auth,
        json={"avatar_key": "mint-fox"},
    )
    assert reset.status_code == 200
    assert reset.json()["avatar_key"] == "mint-fox"


def test_avatar_rejects_unsupported_preset(client, auth):
    response = client.put(
        "/api/presence/avatar",
        headers=auth,
        json={"avatar_key": "../../not-an-avatar"},
    )
    assert response.status_code == 422
