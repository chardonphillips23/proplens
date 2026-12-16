from app.services.comps import compare_price_per_sqft, comparison_label
from tests.conftest import CENTER_LAT, CENTER_LON, add_listing, add_sale

# ---------- pure math ----------


def test_median_and_difference():
    med, diff = compare_price_per_sqft(190.0, [200.0, 210.0, 190.0, 500.0])
    assert med == 205.0  # median ignores the 500 outlier
    assert diff == -7.3


def test_needs_at_least_three_comps():
    assert compare_price_per_sqft(200.0, [200.0, 210.0]) == (None, None)


def test_labels():
    assert comparison_label(-4.4, 5) == "4% below nearby sales"
    assert comparison_label(6.2, 5) == "6% above nearby sales"
    assert comparison_label(1.5, 5) == "In line with nearby sales"
    assert comparison_label(None, 1) == "Not enough nearby sales to compare"


# ---------- endpoint ----------


def test_comps_endpoint_uses_nearby_recent_similar_sales(client, db):
    listing = add_listing(db, price=380_000, sqft=2000)  # $190 / sq ft
    for price in (400_000, 410_000, 420_000):  # $200, $205, $210 / sq ft
        add_sale(db, lon=CENTER_LON + 0.001, lat=CENTER_LAT, price=price, sqft=2000)
    add_sale(db, lon=CENTER_LON + 0.2, lat=CENTER_LAT, price=900_000, sqft=2000)  # too far
    add_sale(db, price=900_000, sqft=2000, days_ago=800)  # too old
    add_sale(db, price=900_000, sqft=5000)  # too different in size

    res = client.get(f"/listings/{listing.id}/comps")
    assert res.status_code == 200
    body = res.json()
    assert len(body["comps"]) == 3
    assert body["median_price_per_sqft"] == 205.0
    assert body["difference_pct"] == -7.3
    assert body["label"] == "7% below nearby sales"
    assert all(c["distance_m"] < 1600 for c in body["comps"])


def test_comps_with_too_few_sales(client, db):
    listing = add_listing(db)
    add_sale(db)
    body = client.get(f"/listings/{listing.id}/comps").json()
    assert body["label"] == "Not enough nearby sales to compare"
    assert body["difference_pct"] is None


def test_comps_validates_query_and_404(client, db):
    listing = add_listing(db)
    assert client.get(f"/listings/{listing.id}/comps?radius_m=50").status_code == 422
    assert client.get("/listings/999999/comps").status_code == 404
