from tests.conftest import CENTER_LAT, CENTER_LON, add_listing, square


def search(client, area, **kwargs):
    return client.post("/listings/search", json={"area": area, **kwargs})


def test_returns_only_homes_inside_the_area(client, db):
    inside = add_listing(db, address="Inside")
    add_listing(db, lon=CENTER_LON + 0.05, lat=CENTER_LAT, address="Outside")

    res = search(client, square(CENTER_LON, CENTER_LAT))
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == inside.id
    assert abs(body["items"][0]["latitude"] - CENTER_LAT) < 1e-6
    assert body["items"][0]["price_per_sqft"] == 200.0


def test_filters_price_beds_baths_sqft(client, db):
    add_listing(db, price=300_000, beds=2, baths=1, sqft=1200, address="Small")
    match = add_listing(db, price=450_000, beds=4, baths=3, sqft=2400, address="Match")
    add_listing(db, price=900_000, beds=5, baths=4, sqft=4000, address="Pricey")

    res = search(
        client,
        square(CENTER_LON, CENTER_LAT),
        filters={
            "min_price": 400_000,
            "max_price": 600_000,
            "min_beds": 3,
            "min_baths": 2.5,
            "min_sqft": 2000,
        },
    )
    assert [i["id"] for i in res.json()["items"]] == [match.id]


def test_sorting_and_pagination(client, db):
    for price in (500_000, 300_000, 400_000):
        add_listing(db, price=price)
    area = square(CENTER_LON, CENTER_LAT)

    asc = search(client, area, sort="price_asc").json()
    assert [i["price"] for i in asc["items"]] == [300_000, 400_000, 500_000]

    desc_page2 = search(client, area, sort="price_desc", page=2, page_size=2).json()
    assert desc_page2["total"] == 3
    assert [i["price"] for i in desc_page2["items"]] == [300_000]


def test_page_size_is_capped(client):
    res = search(client, square(CENTER_LON, CENTER_LAT), page_size=500)
    assert res.status_code == 422


def test_rejects_unclosed_polygon(client):
    area = square(CENTER_LON, CENTER_LAT)
    area["coordinates"][0] = area["coordinates"][0][:-1]
    assert search(client, area).status_code == 422


def test_rejects_self_crossing_polygon(client):
    bowtie = {
        "type": "Polygon",
        "coordinates": [
            [
                [CENTER_LON, CENTER_LAT],
                [CENTER_LON + 0.01, CENTER_LAT + 0.01],
                [CENTER_LON + 0.01, CENTER_LAT],
                [CENTER_LON, CENTER_LAT + 0.01],
                [CENTER_LON, CENTER_LAT],
            ]
        ],
    }
    res = search(client, bowtie)
    assert res.status_code == 422
    assert "crosses itself" in res.json()["detail"]


def test_rejects_area_that_is_too_large(client):
    res = search(client, square(CENTER_LON, CENTER_LAT, half_deg=1.0))
    assert res.status_code == 422
    assert "too large" in res.json()["detail"]


def test_listing_detail_and_404(client, db):
    listing = add_listing(db)
    assert client.get(f"/listings/{listing.id}").json()["address"] == "1 Test St"
    assert client.get("/listings/999999").status_code == 404
