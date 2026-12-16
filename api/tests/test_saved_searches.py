from tests.conftest import CENTER_LAT, CENTER_LON, auth_header, register, square


def payload(name="Downtown 3 bed"):
    return {"name": name, "area": square(CENTER_LON, CENTER_LAT), "filters": {"min_beds": 3}}


def test_requires_sign_in(client):
    assert client.get("/saved-searches").status_code == 401
    assert client.post("/saved-searches", json=payload()).status_code == 401


def test_create_list_and_delete(client):
    headers = auth_header(register(client))
    created = client.post("/saved-searches", json=payload(), headers=headers)
    assert created.status_code == 201
    body = created.json()
    assert body["filters"] == {"min_price": None, "max_price": None, "min_beds": 3, "min_baths": None, "min_sqft": None}
    assert body["area"]["type"] == "Polygon"

    listed = client.get("/saved-searches", headers=headers).json()
    assert [s["id"] for s in listed] == [body["id"]]

    assert client.delete(f"/saved-searches/{body['id']}", headers=headers).status_code == 204
    assert client.get("/saved-searches", headers=headers).json() == []


def test_users_cannot_see_or_delete_each_others_searches(client):
    alice = auth_header(register(client, email="alice@example.com"))
    bob = auth_header(register(client, email="bob@example.com"))
    alice_search = client.post("/saved-searches", json=payload(), headers=alice).json()

    assert client.get("/saved-searches", headers=bob).json() == []
    assert client.delete(f"/saved-searches/{alice_search['id']}", headers=bob).status_code == 404
    assert len(client.get("/saved-searches", headers=alice).json()) == 1


def test_rejects_invalid_area(client):
    headers = auth_header(register(client))
    bad = payload()
    bad["area"] = square(CENTER_LON, CENTER_LAT, half_deg=1.0)
    assert client.post("/saved-searches", json=bad, headers=headers).status_code == 422


def test_limit_per_user(client, monkeypatch):
    from app.services import saved_searches

    monkeypatch.setattr(saved_searches, "MAX_SAVED_SEARCHES_PER_USER", 2)
    headers = auth_header(register(client))
    for i in range(2):
        assert client.post("/saved-searches", json=payload(f"s{i}"), headers=headers).status_code == 201
    assert client.post("/saved-searches", json=payload("one too many"), headers=headers).status_code == 409
