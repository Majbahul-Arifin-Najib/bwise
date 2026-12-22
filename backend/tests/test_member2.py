"""Tests for Member-2: Excel import (1.2), marketplace (2.2), AI budget suggestion (3.3), offers (3.4)."""
import json
from datetime import date, timedelta
from io import BytesIO
from types import SimpleNamespace

import pytest
from openpyxl import Workbook, load_workbook
from sqlalchemy import update

from app import ai
from app.models import Offer, Requirement, RequirementItem, db
from test_api import PRODUCT, PROJECT, Api, app, manager, seller  # noqa: F401  (fixtures)
from test_member1 import CEMENT, add_estimation, add_requirement

TOMORROW = (date.today() + timedelta(days=1)).isoformat()
SHAH = CEMENT | {"brand": "Shah Cement"}


def register_seller(app, kind="raw_material", email="second@example.com", name="Mirpur Supplies", area="Uttara"):
    api = Api(app)
    body = {"accountType": kind, "email": email, "name": name, "password": "correct horse battery"}
    assert api("POST", "/auth/register", body | {"area": area, "shopAddress": "Road 2"}).status_code == 201
    return api


# ---- Marketplace (2.2) ----


@pytest.fixture
def listings(app, seller):
    """Karim Traders (Mirpur) and Mirpur Supplies (Uttara) both sell Shah cement."""
    other = register_seller(app)
    seller("POST", "/products", SHAH)
    seller("POST", "/products", CEMENT | {"name": "Bashundhara Cement", "brand": "Bashundhara", "price": 520})
    seller("POST", "/products", PRODUCT)
    other("POST", "/products", SHAH | {"name": "Shah Cement 50kg", "price": 530})
    other("POST", "/products", CEMENT | {"name": "Rod (12 mm)", "category": "Steel Rod", "brand": "BSRM", "unit": "Ton", "price": 98000})
    basin = register_seller(app, "sanitaryware", "basin@example.com", "Tiles House", "Banani")
    basin("POST", "/products", CEMENT | {"name": "Wash Basin", "category": "Basin", "brand": "RAK", "unit": "Piece", "price": 4500})
    return other


def names(response):
    assert response.status_code == 200, response.json
    return [p["name"] for p in response.json]


def test_marketplace_filters(manager, listings):
    get = lambda query="": names(manager("GET", f"/marketplace{query}"))
    assert len(get()) == 6
    assert get("?q=shah") == ["Shah Cement (50 kg)", "Shah Cement 50kg"]
    assert get("?q=mirpur supplies") == ["Rod (12 mm)", "Shah Cement 50kg"]  # seller name
    assert get("?q=%25") == []  # a literal percent sign, not a wildcard
    assert get("?category=Cement") == ["Bashundhara Cement", "Shah Cement (50 kg)", "Shah Cement 50kg"]
    assert get("?sellerType=sanitaryware") == ["Wash Basin"]
    assert get("?brand=shah%20cement") == ["Shah Cement (50 kg)", "Shah Cement 50kg"]
    assert get("?area=uttara") == ["Rod (12 mm)", "Shah Cement 50kg"]
    assert get("?minPrice=500&maxPrice=530") == ["Bashundhara Cement", "Shah Cement 50kg"]
    assert get("?category=Cement&sort=price_asc") == ["Bashundhara Cement", "Shah Cement 50kg", "Shah Cement (50 kg)"]
    assert get("?category=Cement&sort=price_desc")[0] == "Shah Cement (50 kg)"


@pytest.mark.parametrize(
    "query, field",
    [
        ("sort=cheap", "sort"),
        ("category=Wood", "category"),
        ("sellerType=builder", "sellerType"),
        ("minPrice=-1", "minPrice"),
        ("maxPrice=abc", "maxPrice"),
        ("minPrice=10&maxPrice=5", "maxPrice"),
        ("minPrice=nan", "minPrice"),
        ("q=" + "x" * 101, "q"),
    ],
)
def test_marketplace_rejects_bad_filters(manager, query, field):
    response = manager("GET", f"/marketplace?{query}")
    assert response.status_code == 400 and field in response.json["fields"]


def test_compare_prices_across_sellers(manager, listings):
    rows = {p["name"]: p for p in manager("GET", "/marketplace").json}
    assert rows["Shah Cement (50 kg)"]["compareCount"] == 1
    assert rows["Bashundhara Cement"]["compareCount"] == 0  # another brand
    assert rows["Red Brick"]["compareCount"] == 0

    compare = manager("GET", f"/marketplace/{rows['Shah Cement (50 kg)']['id']}/compare").json
    assert [(o["seller"]["name"], o["price"], o["difference"]) for o in compare["offers"]] == [
        ("Mirpur Supplies", 530, -10),
        ("Karim Traders", 540, 0),
    ]
    assert (compare["lowest"], compare["highest"]) == (530, 540)
    assert manager("GET", "/marketplace/999999/compare").status_code == 404


def test_different_sizes_are_not_compared(app, manager, seller, listings):
    listings("POST", "/products", CEMENT | {"name": "Rod (16 mm)", "category": "Steel Rod", "brand": "BSRM", "unit": "Ton", "price": 96000})
    seller("POST", "/products", CEMENT | {"name": "BSRM Rod 12mm", "category": "Steel Rod", "brand": "BSRM", "unit": "Ton", "price": 97000})
    rows = {p["name"]: p for p in manager("GET", "/marketplace?category=Steel%20Rod").json}
    assert rows["BSRM Rod 12mm"]["compareCount"] == 1
    assert rows["Rod (16 mm)"]["compareCount"] == 0


def test_marketplace_options(manager, listings):
    options = manager("GET", "/marketplace/options").json
    assert options["brands"] == ["Bashundhara", "BSRM", "Generic", "RAK", "Shah Cement"]
    assert options["areas"] == ["Banani", "Mirpur", "Uttara"]
    assert "Basin" in options["categories"]["sanitaryware"]


# ---- Excel import (1.2) ----


def workbook(*rows, title="Sheet1"):
    book = Workbook()
    sheet = book.active
    sheet.title = title
    for row in rows:
        sheet.append(row)
    data = BytesIO()
    book.save(data)
    return data.getvalue()


def upload(api, code, content, name="estimate.xlsx", **form):
    data = {"file": (BytesIO(content), name), **form}
    return api.client.post(
        f"/api/projects/{code}/estimations/read",
        data=data,
        content_type="multipart/form-data",
        headers={"X-Requested-With": "fetch"},
    )


@pytest.fixture
def code(manager):
    return manager("POST", "/projects", PROJECT).json["id"]


def test_template_reads_back_with_only_quantities_to_fill(manager, code):
    response = manager.client.get("/api/estimation-template")
    assert response.status_code == 200
    book = load_workbook(BytesIO(response.data))
    sheet = book["Estimation"]
    assert [c.value for c in sheet[1]] == ["Item", "Category", "Unit", "Quantity"]
    sheet["D2"] = 1200
    sheet["D8"] = "3,500"
    data = BytesIO()
    book.save(data)

    result = upload(manager, code, data.getvalue(), "template.xlsx").json
    assert result["ready"] and result["sheet"] == "Estimation"
    assert result["mapping"] == {"item": 0, "category": 1, "unit": 2, "quantity": 3}
    filled = [i for i in result["items"] if not i["problems"]]
    assert [(i["name"], i["quantity"], i["unit"]) for i in filled] == [
        ("Portland Composite Cement (50 kg)", 1200, "bag"),
        ("Coarse Sand", 3500, "cft"),
    ]
    blank = [i for i in result["items"] if i["problems"]]
    assert blank and all(i["problems"] == {"quantity": "Quantity is missing."} for i in blank)
    assert {i["category"] for i in result["items"]} == {"raw_material", "sanitaryware"}


def test_own_file_with_flags_and_column_choice(manager, code):
    content = workbook(
        ("Rahman Builders - BOQ",),
        (),
        ("SL", "Description of material", "Qty", "UOM", "Rate"),
        (1, "Cement", 1200, "Bags", 540),
        (2, "Steel rod 16mm", "18.5", "MT", 96000),
        (3, "Bricks", "lots", "pcs", 13),
        (4, "", 10, "bag", 1),
        (5, "Wash basin", 6, "dozen", 4000),
        (6, "Sand", -5, "cft", 50),
        (None, None, None, None, None),
        (7, "Commode", 2.0004, "", 9000),
    )
    result = upload(manager, code, content).json
    assert result["mapping"] == {"item": 1, "quantity": 2, "unit": 3}
    rows = {item["row"]: item for item in result["items"]}
    assert rows[4] | {"problems": None} == {
        "row": 4, "name": "Cement", "category": "raw_material", "quantity": 1200, "unit": "bag", "problems": None
    }
    assert rows[4]["problems"] == {}
    assert (rows[5]["quantity"], rows[5]["unit"], rows[5]["problems"]) == (18.5, "ton", {})
    assert set(rows[6]["problems"]) == {"quantity"}
    assert set(rows[7]["problems"]) == {"name"}
    assert rows[8]["category"] == "sanitaryware" and rows[8]["problems"] == {"unit": 'Unit "dozen" is not recognised.'}
    assert set(rows[9]["problems"]) == {"quantity"}
    assert rows[11]["quantity"] == 2.0 and rows[11]["problems"] == {"unit": "Unit is missing."}
    assert result["skipped"] == 1

    # Choosing columns by hand: the rate column as quantity, no unit column.
    chosen = upload(manager, code, content, item="1", quantity="4", unit="").json
    assert chosen["mapping"] == {"item": 1, "quantity": 4}
    assert all(i["problems"].get("unit") == "Unit is missing." for i in chosen["items"])
    assert upload(manager, code, content, item="1", quantity="1").status_code == 400
    assert upload(manager, code, content, item="99").status_code == 400


def test_bad_files(manager, code):
    assert upload(manager, code, b"not a zip").status_code == 400
    assert upload(manager, code, workbook(("Item", "Qty")), "estimate.csv").status_code == 400
    assert upload(manager, code, workbook((1, 2), (3, 4))).status_code == 400  # no header row
    assert upload(manager, code, workbook(("Item", "Qty")), sheet="Nope").status_code == 400
    response = manager.client.post(
        f"/api/projects/{code}/estimations/read", data={}, headers={"X-Requested-With": "fetch"}
    )
    assert response.status_code == 400 and "file" in response.json["fields"]
    big = upload(manager, code, b"x" * (1024 * 1024 + 1))
    assert big.status_code == 413 and "file" in big.json["fields"]


def test_columns_without_a_guess_need_choosing(manager, code):
    result = upload(manager, code, workbook(("Thing", "How many", "Measure"), ("Cement", 5, "bag"))).json
    assert not result["ready"] and result["items"] == []
    assert [c["header"] for c in result["columns"]] == ["Thing", "How many", "Measure"]
    chosen = upload(manager, code, workbook(("Thing", "How many", "Measure"), ("Cement", 5, "bag")), item="0", quantity="1", unit="2")
    assert chosen.json["items"][0]["problems"] == {}


ITEMS = [
    {"name": "Portland Cement", "category": "raw_material", "quantity": 10.5, "unit": "bag"},
    {"name": "Wash Basin", "category": "sanitaryware", "quantity": 2, "unit": "piece"},
]


def test_save_estimation_feeds_expected_cost(manager, seller, code):
    seller("POST", "/products", CEMENT)
    saved = manager("POST", f"/projects/{code}/estimations", {"title": "Phase 1", "items": ITEMS})
    assert saved.status_code == 201 and saved.json["itemCount"] == 2
    assert saved.json["project"]["activity"][0]["text"] == "Estimation imported: Phase 1 (2 items)"
    report = manager("GET", f"/projects/{code}/cost").json
    assert report["estimationId"] == saved.json["id"]
    assert [i["status"] for i in report["items"]] == ["matched", "none"]
    assert report["low"] == 5670


@pytest.mark.parametrize(
    "change, field",
    [
        ({"name": ""}, "items.1.name"),
        ({"quantity": 0}, "items.1.quantity"),
        ({"quantity": "5"}, "items.1.quantity"),
        ({"quantity": 1.0001}, "items.1.quantity"),
        ({"unit": "dozen"}, "items.1.unit"),
        ({"category": "wood"}, "items.1.category"),
    ],
)
def test_save_rejects_bad_rows(manager, code, change, field):
    items = [ITEMS[0], ITEMS[1] | change]
    response = manager("POST", f"/projects/{code}/estimations", {"title": "Phase 1", "items": items})
    assert response.status_code == 400 and field in response.json["fields"]


def test_save_limits(app, manager, seller, code):
    path = f"/projects/{code}/estimations"
    assert "title" in manager("POST", path, {"title": "", "items": ITEMS}).json["fields"]
    assert "items" in manager("POST", path, {"title": "A", "items": []}).json["fields"]
    assert "items" in manager("POST", path, {"title": "A", "items": ITEMS * 251}).json["fields"]
    assert seller("POST", path, {"title": "A", "items": ITEMS}).status_code == 403
    other = Api(app)
    other.register("firm", "other@example.com")
    assert other("POST", path, {"title": "A", "items": ITEMS}).status_code == 404
    manager("POST", f"/projects/{code}/close", {"reason": "Other"})
    assert manager("POST", path, {"title": "A", "items": ITEMS}).status_code == 409
    assert upload(manager, code, workbook(("Item", "Qty"), ("Cement", 1))).status_code == 409


# ---- Offers and orders (3.4) ----


@pytest.fixture
def requirement(app, manager, seller):
    """An open requirement for 10 bags of raw material and 10 sanitaryware items."""
    manager("POST", "/projects", PROJECT)
    seller("POST", "/products", CEMENT)
    requirement = add_requirement(app, "raw_material", "sanitaryware")
    with app.app_context():
        db.session.execute(
            update(RequirementItem).where(RequirementItem.category == "raw_material").values(item_name="Cement")
        )
        db.session.commit()
    return requirement


def offer_body(seller, requirement, price=500, **extra):
    form = seller("GET", f"/requirements/{requirement}/offer").json
    items = [{"itemId": item["id"], "unitPrice": price} for item in form["requirement"]["items"]]
    return {"items": items, "deliveryDays": 7, "validUntil": TOMORROW, "note": "Delivered to site"} | extra


def project_path(manager):
    return f"/projects/{manager('GET', '/projects').json[0]['id']}/offers"


def test_publish_requirement_from_latest_estimation(app, manager, seller):
    code = manager("POST", "/projects", PROJECT).json["id"]
    add_estimation(app, ("Cement", "raw_material", 5, "bag"), ("Basin", "sanitaryware", 2, "piece"))

    response = manager("POST", f"/projects/{code}/requirements", {})

    assert response.status_code == 201, response.json
    assert response.json["status"] == "open"
    assert response.json["itemCount"] == 2
    assert response.json["offers"] == []
    with app.app_context():
        requirement = db.session.scalar(db.select(Requirement).where(Requirement.id == response.json["id"]))
        assert requirement.estimation_id is not None
        assert [(i.item_name, i.category, i.quantity, i.unit) for i in requirement.items] == [
            ("Cement", "raw_material", 5, "bag"),
            ("Basin", "sanitaryware", 2, "piece"),
        ]
    assert seller("GET", "/requirements").json[0]["title"] == response.json["title"]


def test_publish_requirement_validation(app, manager, seller):
    code = manager("POST", "/projects", PROJECT).json["id"]
    path = f"/projects/{code}/requirements"

    assert manager("POST", path, {}).status_code == 409
    add_estimation(app)
    assert manager("POST", path, {}).status_code == 409

    add_estimation(app, ("Cement", "raw_material", 5, "bag"))
    assert manager("POST", path, {}).status_code == 201
    duplicate = manager("POST", path, {})
    assert duplicate.status_code == 409
    assert "already been published" in duplicate.json["error"]
    assert seller("POST", path, {}).status_code == 403


def test_publish_requirement_requires_project_owner(app, manager):
    code = manager("POST", "/projects", PROJECT).json["id"]
    other = Api(app)
    assert other.register("firm", "other-pm@example.com").status_code == 201

    assert other("POST", f"/projects/{code}/requirements", {}).status_code == 404


def test_close_requirement(app, manager):
    code = manager("POST", "/projects", PROJECT).json["id"]
    add_estimation(app, ("Cement", "raw_material", 5, "bag"))
    requirement = manager("POST", f"/projects/{code}/requirements", {}).json

    response = manager("POST", f"/projects/{code}/requirements/{requirement['id']}/close", {})

    assert response.status_code == 200
    assert response.json["status"] == "closed"
    assert manager("POST", f"/projects/{code}/requirements/{requirement['id']}/close", {}).status_code == 409


def test_offer_form_shows_only_my_items_and_expected_prices(seller, requirement):
    form = seller("GET", f"/requirements/{requirement}/offer").json
    assert [i["name"] for i in form["requirement"]["items"]] == ["Cement"]
    assert form["openOffer"] is None


def test_send_offer_and_compare_with_expected_cost(manager, seller, requirement):
    sent = seller("POST", f"/requirements/{requirement}/offers", offer_body(seller, requirement))
    assert sent.status_code == 201, sent.json
    offer = sent.json
    assert (offer["status"], offer["total"], offer["deliveryDays"]) == ("pending", 2500, 7)
    # 5 bags expected at BDT 540 each from the marketplace.
    assert offer["items"][0]["expected"] == {"low": 540, "high": 540, "sellers": 1}
    assert offer["expected"] == {"low": 2700, "high": 2700, "offered": 2500, "pricedItems": 1, "unpricedItems": 0}

    again = seller("POST", f"/requirements/{requirement}/offers", offer_body(seller, requirement))
    assert again.status_code == 409
    assert seller("GET", "/requirements").json[0]["myOffer"] == {"id": offer["id"], "status": "pending"}

    listing = manager("GET", project_path(manager)).json["requirements"][0]
    assert [o["id"] for o in listing["offers"]] == [offer["id"]]
    assert listing["offers"][0]["requirement"]["projectId"]


@pytest.mark.parametrize(
    "change, field",
    [
        ({"items": []}, "items"),
        ({"items": [{"itemId": 999999, "unitPrice": 5}]}, "items.0.itemId"),
        ({"items": [{"itemId": None, "unitPrice": 5}]}, "items.0.itemId"),
        ({"deliveryDays": 0}, "deliveryDays"),
        ({"deliveryDays": 1.5}, "deliveryDays"),
        ({"validUntil": "2020-01-01"}, "validUntil"),
        ({"validUntil": (date.today() + timedelta(days=400)).isoformat()}, "validUntil"),
        ({"note": "x" * 501}, "note"),
    ],
)
def test_bad_offers(seller, requirement, change, field):
    response = seller("POST", f"/requirements/{requirement}/offers", offer_body(seller, requirement) | change)
    assert response.status_code == 400 and field in response.json["fields"], response.json


def test_bad_unit_price_and_items_of_other_kind(app, seller, requirement):
    body = offer_body(seller, requirement)
    body["items"][0]["unitPrice"] = 0
    assert "items.0.unitPrice" in seller("POST", f"/requirements/{requirement}/offers", body).json["fields"]
    body["items"] = body["items"] * 2
    body["items"][0]["unitPrice"] = 5
    assert "items.1.itemId" in seller("POST", f"/requirements/{requirement}/offers", body).json["fields"]
    sanitary = register_seller(app, "sanitaryware", "basin@example.com")
    raw_item = body["items"][0]["itemId"]
    form = sanitary("GET", f"/requirements/{requirement}/offer").json
    bad = offer_body(sanitary, requirement) | {"items": [{"itemId": raw_item, "unitPrice": 5}]}
    assert form["requirement"]["items"][0]["id"] != raw_item
    assert sanitary("POST", f"/requirements/{requirement}/offers", bad).status_code == 400


def test_accept_creates_an_order_the_seller_moves_forward(manager, seller, requirement):
    offer = seller("POST", f"/requirements/{requirement}/offers", offer_body(seller, requirement)).json
    path = f"{project_path(manager)}/{offer['id']}"
    accepted = manager("POST", f"{path}/accept")
    assert accepted.status_code == 200 and accepted.json["status"] == "accepted"
    order = accepted.json["order"]
    assert (order["status"], order["total"], order["code"]) == ("confirmed", 2500, f"ORD-{order['id']:05d}")
    assert manager("POST", f"{path}/accept").status_code == 409
    assert manager("POST", f"{path}/reject").status_code == 409
    assert seller("POST", f"/offers/{offer['id']}/withdraw").status_code == 409

    status = lambda value: seller("POST", f"/orders/{order['id']}/status", {"status": value})
    assert status("completed").status_code == 409  # must be delivered first
    assert status("cancelled").status_code == 400
    assert manager("POST", f"/orders/{order['id']}/status", {"status": "delivered"}).status_code == 403
    assert status("delivered").json["order"]["status"] == "delivered"
    done = status("completed").json["order"]
    assert done["status"] == "completed" and done["deliveredAt"] and done["completedAt"]
    assert status("completed").status_code == 409
    assert seller("GET", "/offers").json[0]["order"]["status"] == "completed"


def test_counter_offer_round(manager, seller, requirement):
    offer = seller("POST", f"/requirements/{requirement}/offers", offer_body(seller, requirement)).json
    path = f"{project_path(manager)}/{offer['id']}"
    assert manager("POST", f"{path}/counter", {"total": 2500}).status_code == 400  # not lower
    assert manager("POST", f"{path}/counter", {"total": 0}).status_code == 400
    countered = manager("POST", f"{path}/counter", {"total": 2300, "note": "Best price?"}).json
    assert (countered["status"], countered["counterTotal"], countered["counterNote"]) == ("countered", 2300, "Best price?")
    assert manager("POST", f"{path}/accept").status_code == 409  # waiting for the seller
    assert manager("POST", f"{path}/counter", {"total": 2000}).status_code == 409

    # The seller revises instead: back to pending, counter cleared.
    revised = seller("PUT", f"/offers/{offer['id']}", offer_body(seller, requirement, price=470)).json
    assert (revised["status"], revised["total"], revised["counterTotal"]) == ("pending", 2350, None)
    manager("POST", f"{path}/counter", {"total": 2300})
    assert seller("POST", f"/offers/{offer['id']}/accept-counter").json["order"]["total"] == 2300


def test_reject_withdraw_and_send_again(manager, seller, requirement):
    first = seller("POST", f"/requirements/{requirement}/offers", offer_body(seller, requirement)).json
    rejected = manager("POST", f"{project_path(manager)}/{first['id']}/reject", {"note": "Too slow"}).json
    assert (rejected["status"], rejected["decisionNote"]) == ("rejected", "Too slow")
    assert seller("PUT", f"/offers/{first['id']}", offer_body(seller, requirement)).status_code == 409
    assert seller("POST", f"/offers/{first['id']}/accept-counter").status_code == 409

    second = seller("POST", f"/requirements/{requirement}/offers", offer_body(seller, requirement)).json
    assert seller("POST", f"/offers/{second['id']}/withdraw").json["status"] == "withdrawn"
    # Withdrawn offers are not shown to the project manager.
    offers = manager("GET", project_path(manager)).json["requirements"][0]["offers"]
    assert [o["id"] for o in offers] == [first["id"]]


def test_expired_and_closed(app, manager, seller, requirement):
    offer = seller("POST", f"/requirements/{requirement}/offers", offer_body(seller, requirement)).json
    with app.app_context():
        db.session.execute(update(Offer).values(valid_until=date.today() - timedelta(days=1)))
        db.session.commit()
    path = f"{project_path(manager)}/{offer['id']}"
    assert manager("GET", project_path(manager)).json["requirements"][0]["offers"][0]["expired"] is True
    assert manager("POST", f"{path}/accept").status_code == 409
    assert manager("POST", f"{path}/counter", {"total": 100}).status_code == 409
    renewed = seller("PUT", f"/offers/{offer['id']}", offer_body(seller, requirement))
    assert renewed.json["expired"] is False

    body = offer_body(seller, requirement)
    code = manager("GET", "/projects").json[0]["id"]
    manager("POST", f"/projects/{code}/close", {"reason": "Other"})
    assert manager("POST", f"{path}/accept").status_code == 409
    assert seller("PUT", f"/offers/{offer['id']}", body).status_code == 409
    assert seller("GET", f"/requirements/{requirement}/offer").status_code == 404
    assert manager("GET", project_path(manager)).status_code == 200


def test_offers_are_private(app, manager, seller, requirement):
    offer = seller("POST", f"/requirements/{requirement}/offers", offer_body(seller, requirement)).json
    rival = register_seller(app)
    assert rival("POST", f"/offers/{offer['id']}/withdraw").status_code == 404
    assert rival("PUT", f"/offers/{offer['id']}", offer_body(seller, requirement)).status_code == 404
    assert rival("GET", "/offers").json == []
    other = Api(app)
    other.register("firm", "other@example.com")
    code = other("POST", "/projects", PROJECT).json["id"]
    assert other("POST", f"/projects/{code}/offers/{offer['id']}/accept").status_code == 404
    assert other("GET", f"/projects/{code}/offers").json["requirements"] == []
    assert manager("GET", "/offers").status_code == 403


# ---- AI budget suggestion (3.3) ----

ADVICE = {
    "summary": "s",
    "budget": "b",
    "costDrivers": [],
    "savings": [],
    "recommendations": ["Compare available sellers."],
    "cautions": ["c"],
}


def test_write_advice_sends_project_facts_to_gemini(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret")
    parsed = ai.Advice(
        summary="Summary",
        budget="Within budget.",
        costDrivers=[],
        savings=[],
        recommendations=["Compare sellers before ordering."],
        cautions=[],
    )
    response = SimpleNamespace(status="completed", output_text=parsed.model_dump_json())
    request = {}

    class Interactions:
        def create(self, **kwargs):
            request.update(kwargs)
            return response

    client = SimpleNamespace(interactions=Interactions(), close=lambda: None)
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)
    facts = {"expectedCost": {"low": 100, "high": 120}, "savings": []}

    advice, model = ai.write_advice(facts)

    assert model == ai.MODEL
    assert advice == parsed.model_dump()
    assert request["model"] == ai.MODEL
    assert json.loads(request["input"]) == ai._compact_facts(facts)
    assert request["system_instruction"] == ai.SYSTEM
    assert request["generation_config"] == {
        "max_output_tokens": 4096,
        "thinking_level": "low",
    }
    assert request["response_format"]["type"] == "text"
    assert request["response_format"]["mime_type"] == "application/json"
    assert request["response_format"]["schema"] == ai.Advice.model_json_schema()
    assert request["store"] is False
    assert request["timeout"] == ai.CALL_TIMEOUT_SECONDS


def test_write_advice_rejects_empty_gemini_response(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret")
    client = SimpleNamespace(
        interactions=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(status="completed", output_text=None)
        ),
        close=lambda: None,
    )
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)

    with pytest.raises(ai.AiUnavailable, match="empty suggestion"):
        ai.write_advice({"expectedCost": {"low": 100, "high": 120}})


def test_write_advice_rejects_incomplete_gemini_interaction(monkeypatch, caplog):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret")
    client = SimpleNamespace(
        interactions=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(status="incomplete", output_text=None)
        ),
        close=lambda: None,
    )
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)

    with pytest.raises(ai.AiUnavailable, match="did not complete"):
        ai.write_advice({"expectedCost": {"low": 100, "high": 120}})

    assert "Gemini interaction did not complete: status=incomplete" in caplog.text


def test_write_advice_rejects_invalid_gemini_json(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret")
    client = SimpleNamespace(
        interactions=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(status="completed", output_text="{invalid")
        ),
        close=lambda: None,
    )
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)

    with pytest.raises(ai.AiUnavailable, match="could not be read"):
        ai.write_advice({"expectedCost": {"low": 100, "high": 120}})


def test_write_advice_reports_gemini_error_without_exposing_api_key(monkeypatch, caplog):
    api_key = "test-gemini-secret"
    monkeypatch.setenv("GEMINI_API_KEY", api_key)
    provider_error = ai.interaction_errors.APIError(
        f"Quota exceeded for {api_key}.",
        request=None,
        body={"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": f"Quota exceeded for {api_key}."}},
    )
    provider_error.status_code = 429

    class Interactions:
        def create(self, **kwargs):
            raise provider_error

    client = SimpleNamespace(interactions=Interactions(), close=lambda: None)
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)
    monkeypatch.setattr(ai.time, "sleep", lambda delay: None)
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", ai.MODEL)

    with pytest.raises(ai.AiUnavailable) as caught:
        ai.write_advice({"expectedCost": {"low": 100, "high": 120}})

    assert caught.value.message == ai.QUOTA_MESSAGE
    assert caught.value.status == 429
    assert api_key not in caught.value.message
    assert "Gemini API retry attempt" in caplog.text
    assert api_key not in caplog.text


def test_write_advice_retries_then_uses_fallback_model(monkeypatch, caplog):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret")
    monkeypatch.setenv("GEMINI_MODEL", "primary-model")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "fallback-model")
    delays = []
    calls = []
    parsed = ai.Advice(summary="Summary", budget="Within budget.", costDrivers=[], savings=[], recommendations=[], cautions=[])
    response = SimpleNamespace(status="completed", output_text=parsed.model_dump_json())

    class Interactions:
        def create(self, **kwargs):
            calls.append(kwargs["model"])
            if kwargs["model"] == "primary-model":
                error = ai.interaction_errors.APIError(
                    "High demand.",
                    request=None,
                    body={"error": {"code": 503, "status": "UNAVAILABLE", "message": "High demand."}},
                )
                error.status_code = 503
                raise error
            return response

    client = SimpleNamespace(interactions=Interactions(), close=lambda: None)
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)
    monkeypatch.setattr(ai.time, "sleep", delays.append)

    advice, model = ai.write_advice({"expectedCost": {"low": 100, "high": 120}})

    assert advice == parsed.model_dump()
    assert model == "fallback-model"
    assert calls == ["primary-model"] * 3 + ["fallback-model"]
    assert delays == [1, 2]
    assert "Gemini API fallback attempt" in caplog.text


def test_write_advice_timeout_returns_friendly_error(monkeypatch, caplog):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", ai.MODEL)

    class Interactions:
        def create(self, **kwargs):
            raise TimeoutError("SDK timed out")

    client = SimpleNamespace(interactions=Interactions(), close=lambda: None)
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)
    monkeypatch.setattr(ai.time, "sleep", lambda delay: None)

    with pytest.raises(ai.AiUnavailable) as caught:
        ai.write_advice({"expectedCost": {"low": 100, "high": 120}})

    assert caught.value.message == ai.TIMEOUT_MESSAGE
    assert "error_type=timeout" in caplog.text
    assert "elapsed_ms=" in caplog.text


def test_write_advice_timeout_moves_to_the_fallback_model(monkeypatch, caplog):
    import httpx2

    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret")
    monkeypatch.setenv("GEMINI_MODEL", "primary-model")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "fallback-model")
    parsed = ai.Advice(summary="Summary", budget="Within budget.", costDrivers=[], savings=[], recommendations=[], cautions=[])
    models = []

    class Interactions:
        def create(self, **kwargs):
            models.append(kwargs["model"])
            if kwargs["model"] == "primary-model":
                raise ai.interaction_errors.APITimeoutError(request=httpx2.Request("POST", "https://example.test"))
            return SimpleNamespace(status="completed", output_text=parsed.model_dump_json())

    client = SimpleNamespace(interactions=Interactions(), close=lambda: None)
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)
    monkeypatch.setattr(ai.time, "sleep", lambda delay: pytest.fail("a timeout must not wait and retry the same model"))

    advice, model = ai.write_advice({"expectedCost": {"low": 100, "high": 120}})

    assert model == "fallback-model" and models == ["primary-model", "fallback-model"]
    assert advice["summary"] == "Summary"
    assert "error_type=timeout" in caplog.text


def test_write_advice_skips_not_found_primary_model(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret")
    monkeypatch.setenv("GEMINI_MODEL", "missing-model")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "fallback-model")
    calls = []
    parsed = ai.Advice(summary="Summary", budget="Within budget.", costDrivers=[], savings=[], recommendations=[], cautions=[])
    response = SimpleNamespace(status="completed", output_text=parsed.model_dump_json())

    class Interactions:
        def create(self, **kwargs):
            calls.append(kwargs["model"])
            if kwargs["model"] == "missing-model":
                error = ai.interaction_errors.APIError(
                    "Model not found.",
                    request=None,
                    body={"error": {"code": 404, "status": "NOT_FOUND", "message": "Model not found."}},
                )
                error.status_code = 404
                raise error
            return response

    client = SimpleNamespace(interactions=Interactions(), close=lambda: None)
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)

    advice, model = ai.write_advice({"expectedCost": {"low": 100, "high": 120}})

    assert advice == parsed.model_dump()
    assert model == "fallback-model"
    assert calls == ["missing-model", "fallback-model"]


def test_write_advice_does_not_retry_bad_request(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret")
    calls = []
    provider_error = ai.interaction_errors.APIError(
        "Invalid request.",
        request=None,
        body={"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "Invalid request."}},
    )
    provider_error.status_code = 400

    class Interactions:
        def create(self, **kwargs):
            calls.append(kwargs["model"])
            raise provider_error

    client = SimpleNamespace(interactions=Interactions(), close=lambda: None)
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)
    monkeypatch.setattr(ai.time, "sleep", lambda delay: pytest.fail("bad requests must not be retried"))

    with pytest.raises(ai.AiUnavailable, match="AI service returned an error"):
        ai.write_advice({"expectedCost": {"low": 100, "high": 120}})

    assert len(calls) == 1


def test_write_advice_explains_unavailable_gemini_free_tier(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret")
    provider_message = "The Gemini API free tier is not available for this project."
    provider_error = ai.interaction_errors.APIError(
        provider_message,
        request=None,
        body={"error": {"code": 403, "message": provider_message}},
    )
    provider_error.status_code = 403

    def reject(**kwargs):
        raise provider_error

    client = SimpleNamespace(
        interactions=SimpleNamespace(create=reject),
        close=lambda: None,
    )
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)

    with pytest.raises(ai.AiUnavailable) as caught:
        ai.write_advice({"expectedCost": {"low": 100, "high": 120}})

    assert "Gemini free-tier access is unavailable" in caught.value.message
    assert "paid charges may apply" in caught.value.message
    assert provider_message in caught.value.message


@pytest.fixture
def fake_ai(monkeypatch):
    calls = []

    def write(facts):
        calls.append(facts)
        return ADVICE, ai.MODEL

    monkeypatch.setattr(ai, "write_advice", write)
    return calls


def test_advice_needs_priced_items(app, manager, seller, code, fake_ai):
    path = f"/projects/{code}/advice"
    assert manager("GET", path).json == {"latest": None}
    assert manager("POST", path, {}).status_code == 409  # no estimation
    add_estimation(app, ("Plywood", "raw_material", 3, "piece"))
    assert manager("POST", path, {}).status_code == 409  # nothing priced
    assert manager("POST", path, {"estimationId": "1"}).status_code == 400
    assert fake_ai == []


def test_advice_facts_and_saving(app, manager, seller, code, fake_ai):
    other = register_seller(app)
    seller("POST", "/products", CEMENT)
    other("POST", "/products", CEMENT | {"name": "Shah Cement 50kg", "price": 500})
    seller("POST", "/products", CEMENT | {"name": "Rod 16 mm", "category": "Steel Rod", "unit": "Ton", "price": 96000})
    add_estimation(
        app,
        ("Portland Cement", "raw_material", 100, "bag"),
        ("Rod (16mm)", "raw_material", 2, "ton"),
        ("Wash Basin", "sanitaryware", 2, "piece"),
    )
    path = f"/projects/{code}/advice"
    saved = manager("POST", path, {})
    assert saved.status_code == 201
    facts = fake_ai[0]
    assert facts["expectedCost"] | {} == {
        "low": 242000, "high": 246000, "pricedItems": 2, "unpricedItems": 1,
        "shareOfBudgetAtLowest": 16.1, "shareOfBudgetAtHighest": 16.4,
    }
    assert facts["budget"]["position"] == "within" and facts["budget"]["leftAtHighest"] == 1254000
    assert [d["item"] for d in facts["costDrivers"]] == ["Rod (16mm)", "Portland Cement"]
    assert [item["name"] for item in facts["items"]] == [
        "Portland Cement",
        "Rod (16mm)",
        "Wash Basin",
    ]
    assert facts["items"][0]["quantity"] == 100
    assert facts["items"][0]["lowestOffer"]["seller"] == "Mirpur Supplies"
    assert facts["items"][2]["lowestOffer"] is None
    assert facts["savings"] == [
        {
            "item": "Portland Cement",
            "cheapest": {"product": "Shah Cement 50kg", "seller": "Mirpur Supplies", "unitPrice": 500, "unit": "Bag", "total": 50000},
            "dearest": {"product": "Shah Cement (50 kg)", "seller": "Karim Traders", "unitPrice": 540, "unit": "Bag", "total": 54000},
            "saving": 4000,
            "sellerCount": 2,
        }
    ]
    assert facts["unpriced"] == [{"item": "Wash Basin", "reason": "no matching product"}]
    assert saved.json["latest"]["advice"] == ADVICE

    manager("POST", path, {})
    latest = manager("GET", path).json["latest"]
    assert latest["model"] == ai.MODEL and latest["facts"]["project"]["name"] == "Test Tower"
    assert seller("GET", path).status_code == 403


def test_advice_errors_are_shown(app, manager, seller, code, monkeypatch):
    seller("POST", "/products", CEMENT)
    add_estimation(app, ("Cement", "raw_material", 1, "bag"))

    def fail(facts):
        raise ai.AiUnavailable("AI suggestions are not set up.")

    monkeypatch.setattr(ai, "write_advice", fail)
    response = manager("POST", f"/projects/{code}/advice", {})
    assert response.status_code == 503 and response.json["error"] == "AI suggestions are not set up."
    assert manager("GET", f"/projects/{code}/advice").json == {"latest": None}


def test_advice_unexpected_error_returns_json(app, manager, seller, code, monkeypatch):
    seller("POST", "/products", CEMENT)
    add_estimation(app, ("Cement", "raw_material", 1, "bag"))

    def fail(facts):
        raise RuntimeError("Unexpected failure")

    monkeypatch.setattr(ai, "write_advice", fail)
    response = manager("POST", f"/projects/{code}/advice", {})

    assert response.status_code == 500
    assert response.json["error"] == "Something went wrong on the server."


def test_advice_route_returns_gemini_error(app, manager, seller, code, monkeypatch, caplog):
    seller("POST", "/products", CEMENT)
    add_estimation(app, ("Cement", "raw_material", 1, "bag"))
    provider_message = "The Gemini API free tier is not available for this project."
    provider_error = ai.interaction_errors.APIError(
        provider_message,
        request=None,
        body={"error": {"code": 403, "status": "PERMISSION_DENIED", "message": provider_message}},
    )
    provider_error.status_code = 403

    class Interactions:
        def create(self, **kwargs):
            raise provider_error

    client = SimpleNamespace(interactions=Interactions(), close=lambda: None)
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret")
    monkeypatch.setattr(ai.genai, "Client", lambda **kwargs: client)

    result = manager("POST", f"/projects/{code}/advice", {})

    assert result.status_code == 503
    assert "Gemini free-tier access is unavailable" in result.json["error"]
    assert provider_message in result.json["error"]
    assert "Gemini API request failed" in caplog.text
    assert manager("GET", f"/projects/{code}/advice").json == {"latest": None}


def test_advice_without_gemini_credentials(app, manager, seller, code, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    seller("POST", "/products", CEMENT)
    add_estimation(app, ("Cement", "raw_material", 1, "bag"))
    response = manager("POST", f"/projects/{code}/advice", {})
    assert response.status_code == 503 and "GEMINI_API_KEY" in response.json["error"]


def test_requirements_with_offers_cannot_be_deleted(app, manager, seller, requirement):
    """Orders are sales history for dashboards (3.5) and best sellers (3.6): close requirements instead."""
    from sqlalchemy.exc import IntegrityError

    from app.models import Order, Requirement

    offer = seller("POST", f"/requirements/{requirement}/offers", offer_body(seller, requirement)).json
    manager("POST", f"{project_path(manager)}/{offer['id']}/accept")
    with app.app_context():
        db.session.delete(db.session.get(Requirement, requirement))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()
        assert db.session.query(Order).count() == 1
