"""Tests for Member-3: requirements (1.3), nearby sellers (2.3), dashboards (3.5), reviews and best sellers (3.6)."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select, text

from app.cli import add_missing_columns
from app.locations import AREAS, area_point, distance_km, place
from app.models import Seller, db
from test_api import PROJECT, Api, app, manager, seller  # noqa: F401  (fixtures)
from test_member2 import offer_body, register_seller

TODAY = date.today()
NEXT_WEEK = (TODAY + timedelta(days=7)).isoformat()
ITEMS = [
    {"name": "Portland Cement", "category": "raw_material", "quantity": 50, "unit": "bag"},
    {"name": "Wash Basin", "category": "sanitaryware", "quantity": 2, "unit": "piece"},
]
SAND = {"name": "Sand", "category": "raw_material", "quantity": 100, "unit": "cft"}
REQUIREMENT = {
    "title": "Ground floor slab",
    "area": "Tongi",
    "neededBy": NEXT_WEEK,
    "description": "Deliver before 10 am.",
    "items": ITEMS,
}


@pytest.fixture
def code(manager):
    return manager("POST", "/projects", PROJECT).json["id"]


def publish(manager, code, **change):
    return manager("POST", f"/projects/{code}/requirements", REQUIREMENT | change)


def seller_id(app, name):
    with app.app_context():
        return db.session.scalar(select(Seller.id).where(Seller.shop_name == name))


# ---- Requirements (1.3) ----


def test_publish_with_own_items(manager, seller, code):
    response = publish(manager, code)
    assert response.status_code == 201, response.json
    requirement = response.json
    assert (requirement["title"], requirement["area"], requirement["neededBy"]) == ("Ground floor slab", "Tongi", NEXT_WEEK)
    assert [i["name"] for i in requirement["items"]] == ["Portland Cement", "Wash Basin"]
    assert requirement["editable"] and requirement["deletable"] and not requirement["fromEstimation"]
    assert requirement["offers"] == {"total": 0, "waiting": 0, "accepted": 0}

    listed = manager("GET", f"/projects/{code}/requirements").json
    assert listed["project"]["id"] == code and [r["id"] for r in listed["requirements"]] == [requirement["id"]]
    mine = manager("GET", "/my-requirements").json
    assert mine[0]["project"] == {"id": code, "name": PROJECT["name"], "status": "Planning"}

    # The raw material seller sees only the cement, when it is needed and how far the site is.
    found = seller("GET", "/requirements").json[0]
    assert [i["name"] for i in found["items"]] == ["Portland Cement"]
    assert found["neededBy"] == NEXT_WEEK
    assert 8 < found["distance"]["km"] < 12 and found["distance"]["approximate"]

    assert seller("POST", f"/projects/{code}/requirements", REQUIREMENT).status_code == 403
    stranger = Api(manager.client.application)
    stranger.register("individual", "other@example.com", "Someone Else")
    assert stranger("GET", f"/projects/{code}/requirements").status_code == 404


@pytest.mark.parametrize(
    "change, field",
    [
        ({"items": []}, "items"),
        ({"title": ""}, "title"),
        ({"area": " "}, "area"),
        ({"neededBy": (TODAY - timedelta(days=2)).isoformat()}, "neededBy"),
        ({"neededBy": "31/12/2026"}, "neededBy"),
        ({"items": [ITEMS[0] | {"quantity": 0}]}, "items.0.quantity"),
        ({"items": [ITEMS[0], ITEMS[1] | {"category": "paint"}]}, "items.1.category"),
        ({"items": [ITEMS[0] | {"unit": "lorry"}]}, "items.0.unit"),
        ({"items": [ITEMS[0] | {"name": ""}]}, "items.0.name"),
    ],
)
def test_publish_rejects_bad_input(manager, code, change, field):
    response = publish(manager, code, **change)
    assert response.status_code == 400 and field in response.json["fields"]


def test_edit_until_a_seller_sends_an_offer(manager, seller, code):
    requirement = publish(manager, code).json
    base = f"/projects/{code}/requirements/{requirement['id']}"
    changed = manager("PUT", base, REQUIREMENT | {"title": "Slab and walls", "neededBy": "", "items": [ITEMS[0]]})
    assert changed.status_code == 200, changed.json
    assert (changed.json["title"], changed.json["neededBy"], changed.json["itemCount"]) == ("Slab and walls", None, 1)

    added = manager("POST", f"{base}/items", SAND)
    assert added.status_code == 201 and [i["name"] for i in added.json["items"]] == ["Portland Cement", "Sand"]
    bad = manager("POST", f"{base}/items", SAND | {"quantity": -1})
    assert bad.status_code == 400 and "quantity" in bad.json["fields"]
    cement, sand = [i["id"] for i in added.json["items"]]
    assert manager("DELETE", f"{base}/items/{sand}").json["itemCount"] == 1
    assert manager("DELETE", f"{base}/items/{cement}").status_code == 409  # the last item
    assert manager("DELETE", f"{base}/items/999999").status_code == 404

    seller("POST", f"/requirements/{requirement['id']}/offers", offer_body(seller, requirement["id"]))
    locked = manager("GET", f"/projects/{code}/requirements").json["requirements"][0]
    assert not locked["editable"] and not locked["deletable"]
    assert locked["offers"] == {"total": 1, "waiting": 1, "accepted": 0}
    assert manager("PUT", base, REQUIREMENT).status_code == 409
    assert manager("POST", f"{base}/items", SAND).status_code == 409
    assert manager("DELETE", base).status_code == 409
    # Closing it still works (Member-2's endpoint).
    assert manager("POST", f"{base}/close").json["status"] == "closed"


def test_delete_without_offers(manager, seller, code):
    requirement = publish(manager, code).json
    path = f"/projects/{code}/requirements/{requirement['id']}"
    assert manager("DELETE", path).status_code == 204
    assert manager("GET", "/my-requirements").json == []
    assert seller("GET", "/requirements").json == []
    assert manager("DELETE", path).status_code == 404


def test_estimation_publishing_still_works(app, manager, code):
    from test_member1 import add_estimation

    add_estimation(app, ("Cement", "raw_material", 5, "bag"))
    response = manager("POST", f"/projects/{code}/requirements", {})
    assert response.status_code == 201 and response.json["itemCount"] == 1
    listed = manager("GET", f"/projects/{code}/requirements").json
    assert listed["requirements"][0]["fromEstimation"] and listed["estimations"][0]["items"][0]["name"] == "Cement"


# ---- Nearby sellers (2.3) ----


def test_area_lookup_and_distance():
    assert area_point("Mirpur 10, Dhaka") == AREAS["Mirpur"]
    assert area_point("DIT Road, Merul Badda") == AREAS["Merul Badda"]
    assert area_point("Badda") == AREAS["Badda"]
    assert area_point("Bashundhara R/A") == AREAS["Bashundhara R/A"]
    assert area_point("Somewhere else") is None
    assert place(23.8, 90.4, "Mirpur") == (23.8, 90.4, False)
    assert place(None, None, "Road 3", "Banani") == (*AREAS["Banani"], True)
    assert distance_km(23.8, 90.4, 23.8, 90.4) == 0
    assert 9 < distance_km(*AREAS["Mirpur"], *AREAS["Tongi"]) < 11


def test_nearby_sellers(app, manager, seller, code):
    register_seller(app, "sanitaryware", "banani@example.com", "Banani Sanitary", "Banani")
    register_seller(app, "raw_material", "far@example.com", "Savar Bricks", "Savar")
    register_seller(app, "raw_material", "nowhere@example.com", "Hidden Shop", "Atlantis")

    origins = manager("GET", "/nearby/origins").json
    assert origins["shop"] is None and origins["projects"][0]["id"] == code and origins["projects"][0]["approximate"]
    assert {"name": "Mirpur", "lat": AREAS["Mirpur"][0], "lng": AREAS["Mirpur"][1]} in origins["areas"]

    lat, lng = AREAS["Mirpur"]
    result = manager("GET", f"/nearby?lat={lat}&lng={lng}&radius=10").json
    assert [s["name"] for s in result["sellers"]] == ["Karim Traders", "Banani Sanitary"]
    assert result["withoutLocation"] == 1 and result["sellers"][0]["distanceKm"] == 0
    assert result["sellers"][0]["approximate"] and not result["sellers"][0]["isYou"]
    only = manager("GET", f"/nearby?lat={lat}&lng={lng}&radius=50&type=sanitaryware").json
    assert [s["name"] for s in only["sellers"]] == ["Banani Sanitary"]
    assert len(manager("GET", f"/nearby?lat={lat}&lng={lng}&radius=50").json["sellers"]) == 3
    for query in ("", "?lat=10&lng=90.4", f"?lat={lat}&lng={lng}&radius=500", f"?lat={lat}&lng={lng}&type=paint"):
        assert manager("GET", f"/nearby{query}").status_code == 400

    # The seller pins the shop's exact location.
    pinned = seller("PUT", "/seller/location", {"latitude": 23.81, "longitude": 90.37})
    assert pinned.status_code == 200 and pinned.json["approximate"] is False and pinned.json["lat"] == 23.81
    assert seller("PUT", "/seller/location", {"latitude": 40, "longitude": 90.37}).status_code == 400
    assert manager("PUT", "/seller/location", {"latitude": 23.81, "longitude": 90.37}).status_code == 403
    shop = seller("GET", "/nearby/origins").json
    assert shop["projects"] == [] and shop["shop"]["lat"] == 23.81 and not shop["shop"]["approximate"]
    mine = seller("GET", f"/nearby?lat={lat}&lng={lng}").json["sellers"][0]
    assert mine["isYou"] and not mine["approximate"] and 0 < mine["distanceKm"] < 1


# ---- Reviews and best sellers (3.6) ----


def ranking(api, kind="raw_material"):
    rows = next(c for c in api("GET", "/best-sellers").json if c["type"] == kind)["sellers"]
    return [(r["name"], r["average"], r["reviewCount"], r["isBestSeller"]) for r in rows]


def test_reviews_and_best_sellers(app, manager, seller):
    register_seller(app)  # Mirpur Supplies, raw material
    register_seller(app, "sanitaryware", "basin@example.com", "Tiles House", "Banani")
    second = Api(app)
    second.register("individual", "nusrat@example.com", "Nusrat J.")
    karim, supplies = seller_id(app, "Karim Traders"), seller_id(app, "Mirpur Supplies")

    assert ranking(manager) == [("Karim Traders", None, 0, False), ("Mirpur Supplies", None, 0, False)]
    first = manager("PUT", f"/sellers/{karim}/review", {"rating": 4, "comment": "Good"})
    assert first.status_code == 200, first.json
    assert (first.json["average"], first.json["count"], first.json["mine"]["rating"]) == (4, 1, 4)
    assert second("PUT", f"/sellers/{karim}/review", {"rating": 5}).json["average"] == 4.5
    manager("PUT", f"/sellers/{supplies}/review", {"rating": 5})
    assert ranking(manager) == [("Mirpur Supplies", 5, 1, True), ("Karim Traders", 4.5, 2, False)]

    # Changing a review replaces it; it is not counted twice.
    changed = manager("PUT", f"/sellers/{karim}/review", {"rating": 5, "comment": "Even better"})
    assert (changed.json["average"], changed.json["count"], changed.json["isBestSeller"]) == (5, 2, True)
    assert ranking(manager)[0] == ("Karim Traders", 5, 2, True)
    assert ranking(manager, "sanitaryware") == [("Tiles House", None, 0, False)]

    for bad in ({"rating": 6}, {"rating": "5"}, {"rating": 0}, {"rating": 3, "comment": "x" * 501}):
        assert manager("PUT", f"/sellers/{karim}/review", bad).status_code == 400
    assert seller("PUT", f"/sellers/{supplies}/review", {"rating": 1}).status_code == 403
    assert manager("PUT", "/sellers/999999/review", {"rating": 3}).status_code == 404
    as_seller = seller("GET", f"/sellers/{karim}/reviews").json
    assert not as_seller["canReview"] and as_seller["mine"] is None and as_seller["rank"] == 1

    assert second("DELETE", f"/sellers/{karim}/review").json["count"] == 1
    assert second("DELETE", f"/sellers/{karim}/review").status_code == 404
    lat, lng = AREAS["Mirpur"]
    found = {s["name"]: s for s in manager("GET", f"/nearby?lat={lat}&lng={lng}&radius=50").json["sellers"]}
    assert found["Karim Traders"]["isBestSeller"] and found["Karim Traders"]["rating"] == 5
    assert not found["Mirpur Supplies"]["isBestSeller"]


def test_seed_reviews(app):
    Api(app).register("raw_material", "karim@buildwise.example", "Karim Traders")
    Api(app).register("firm", "rahman@buildwise.example", "Rahman Builders Ltd.")
    runner = app.test_cli_runner()
    assert "Added 1 sample review." in runner.invoke(args=["seed-reviews"]).output
    assert "already" in runner.invoke(args=["seed-reviews"]).output


# ---- Dashboards (3.5) ----


def test_manager_dashboard(manager, seller, code):
    requirement = publish(manager, code).json
    offer = seller("POST", f"/requirements/{requirement['id']}/offers", offer_body(seller, requirement["id"])).json
    data = manager("GET", "/dashboard").json
    assert data["role"] == "project_manager"
    summary = data["summary"]
    assert (summary["projects"], summary["activeProjects"], summary["openRequirements"], summary["offers"]) == (1, 1, 1, 1)
    assert summary["offerStatus"]["pending"] == 1 and summary["orders"] == 0
    assert summary["plannedBudget"] == PROJECT["budget"]
    assert data["projects"][0]["id"] == code and data["projects"][0]["offers"] == 1
    assert data["recentOffers"][0]["seller"]["name"] == "Karim Traders"
    assert [c["type"] for c in data["bestSellers"]] == ["raw_material", "sanitaryware"]

    manager("POST", f"/projects/{code}/offers/{offer['id']}/accept")
    summary = manager("GET", "/dashboard").json["summary"]
    assert summary["orders"] == 1 and summary["ordered"] == offer["total"] and summary["offerStatus"]["accepted"] == 1


def test_seller_dashboard(manager, seller, code):
    requirement = publish(manager, code).json
    data = seller("GET", "/dashboard").json
    assert data["role"] == "seller" and data["summary"]["openRequirements"] == 1
    assert data["matchingRequirements"][0]["itemCount"] == 1 and data["matchingRequirements"][0]["myOffer"] is None

    offer = seller("POST", f"/requirements/{requirement['id']}/offers", offer_body(seller, requirement["id"])).json
    manager("POST", f"/projects/{code}/offers/{offer['id']}/accept")
    data = seller("GET", "/dashboard").json
    summary = data["summary"]
    assert summary["orders"] == 1 and summary["sales"] == offer["total"] and summary["waitingOffers"] == 0
    assert len(data["monthlySales"]) == 6 and data["monthlySales"][-1]["sales"] == offer["total"]
    assert data["matchingRequirements"][0]["myOffer"] == "accepted"
    assert (summary["rank"], summary["outOf"], summary["isBestSeller"]) == (1, 1, False)


# ---- Setup ----


def test_init_db_adds_the_needed_by_column(app):
    with app.app_context():
        with db.engine.begin() as connection:
            connection.execute(text("ALTER TABLE requirements DROP COLUMN needed_by"))
        assert add_missing_columns() == ["requirements.needed_by"]
        assert add_missing_columns() == []
