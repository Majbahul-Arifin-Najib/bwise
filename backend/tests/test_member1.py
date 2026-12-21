"""Tests for expected cost (3.1), messaging (3.2) and the pages they start from."""
import pytest
from sqlalchemy import select

from app.matching import kind_of, same_spec, same_unit
from app.models import Estimation, EstimationItem, Product, Project, Requirement, RequirementItem, User, db
from test_api import PRODUCT, PROJECT, Api, app, manager, seller  # noqa: F401  (fixtures)

CEMENT = PRODUCT | {"name": "Shah Cement (50 kg)", "category": "Cement", "unit": "Bag", "price": 540}


# ---- Matching ----


@pytest.mark.parametrize(
    "name, seller_type, kind",
    [
        ("Portland Composite Cement (Crown/Holcim)", "raw_material", "Cement"),
        ("BSRM 60G Deformed Steel Rod (16mm)", "raw_material", "Steel Rod"),
        ("Sylhet Sand (Coarse FM 2.5)", "raw_material", "Sand"),
        ("First Class Red Clay Bricks", "raw_material", "Bricks"),
        ("Cement Bricks", "raw_material", "Bricks"),
        ("Ceramic Wash Basin (Countertop)", "sanitaryware", "Basin"),
        ("Concealed Cistern Commode with Soft-Close Seat", "sanitaryware", "Commode"),
        ("CPVC Cold/Hot Water Pipe (1 inch, 10ft)", "sanitaryware", "Pipe"),
        ("Chrome Finish Basin Mixer Tap", "sanitaryware", "Tap"),
        ("Wall-hung Water Closet (RAK Ceramics)", "sanitaryware", "Commode"),
        ("Pipe Fittings", "sanitaryware", "Fittings"),
        ("Plywood", "raw_material", None),
        ("Thousand nails", "raw_material", None),
    ],
)
def test_kind_of(name, seller_type, kind):
    assert kind_of(name, seller_type) == kind


@pytest.mark.parametrize(
    "item, product, same",
    [
        ("Rod (16mm)", "KSRM 500W Rod (16 mm)", True),
        ("Rod (16mm)", "BSRM Rod (12 mm)", False),
        ("Rod", "BSRM Rod (12 mm)", True),
        ("Sand (Coarse FM 2.5)", "Sylhet Sand (coarse)", True),
        ("Sand (Coarse FM 2.5)", "Local Sand (fine)", False),
        ("Stone (3/4 inch)", 'Stone 3/4"', True),
        ("Stone (3/4 inch)", "Stone (1/2 inch)", False),
    ],
)
def test_same_spec(item, product, same):
    assert same_spec(item, product) is same


def test_same_unit():
    assert same_unit("bag", "Bag") and same_unit("bags", "Bag") and not same_unit("kg", "Ton")


# ---- Expected cost ----


def add_estimation(app, *items):
    with app.app_context():
        estimation = Estimation(project_id=db.session.scalar(select(Project.id)), title="Phase 1")
        db.session.add(estimation)
        db.session.flush()
        for name, category, quantity, unit in items:
            db.session.add(
                EstimationItem(
                    estimation_id=estimation.id, item_name=name, category=category, quantity=quantity, unit=unit
                )
            )
        db.session.commit()


@pytest.fixture
def cost_url(app, manager):
    return f"/projects/{manager('POST', '/projects', PROJECT).json['id']}/cost"


def test_cost_without_an_estimation(manager, cost_url):
    report = manager("GET", cost_url).json
    assert report["estimations"] == [] and report["items"] == []


def test_cost_range_and_flags(app, manager, seller, cost_url):
    seller("POST", "/products", CEMENT)
    seller("POST", "/products", CEMENT | {"name": "Other Cement", "price": 500.5})
    seller("POST", "/products", CEMENT | {"name": "Gone Cement", "price": 1, "stock": "Out of stock"})
    seller("POST", "/products", CEMENT | {"name": "Rod 16 mm", "category": "Steel Rod", "unit": "Ton", "price": 96000})
    add_estimation(
        app,
        ("Portland Cement", "raw_material", 10.5, "bags"),
        ("Rod (16mm)", "raw_material", 500, "kg"),
        ("Wash Basin", "sanitaryware", 2, "piece"),
    )
    report = manager("GET", cost_url).json
    cement, rod, basin = report["items"]
    assert (cement["status"], cement["productCount"]) == ("matched", 2)
    assert (cement["low"]["total"], cement["high"]["total"]) == (5255.25, 5670)
    assert (rod["status"], basin["status"]) == ("unit", "none")
    assert (report["low"], report["high"], report["flagged"]) == (5255.25, 5670, 2)


def test_manual_match(app, manager, seller, cost_url):
    seller("POST", "/products", CEMENT | {"name": "Rod 16 mm", "category": "Steel Rod", "unit": "Ton", "price": 96000})
    add_estimation(app, ("Rod (16mm)", "raw_material", 500, "kg"), ("Wash Basin", "sanitaryware", 2, "piece"))
    with app.app_context():
        product_id = db.session.scalar(select(Product.id))
    rod, basin = manager("GET", cost_url).json["items"]
    path = f"{cost_url}/items/{rod['id']}/match"

    missing = manager("PUT", path, {"productId": product_id})
    assert missing.status_code == 400 and "factor" in missing.json["fields"]
    for factor in (0, -1, "1", float("nan"), True):
        assert manager("PUT", path, {"productId": product_id, "factor": factor}).status_code == 400
    assert manager("PUT", path, {"productId": 999999, "factor": 1}).status_code == 400
    wrong_kind = f"{cost_url}/items/{basin['id']}/match"
    assert manager("PUT", wrong_kind, {"productId": product_id, "factor": 1}).status_code == 400

    report = manager("PUT", path, {"productId": product_id, "factor": 0.001}).json
    assert report["items"][0]["status"] == "manual"
    assert report["low"] == report["high"] == 48000 and report["flagged"] == 1

    assert manager("DELETE", path).json["items"][0]["status"] == "unit"

    # Removing the product puts the item back on the flagged list.
    manager("PUT", path, {"productId": product_id, "factor": 0.001})
    assert seller("DELETE", "/products/KT-ROD-001").status_code == 204
    assert manager("GET", cost_url).json["items"][0]["status"] == "none"


def test_cost_is_private_and_read_only_when_closed(app, manager, seller, cost_url):
    add_estimation(app, ("Cement", "raw_material", 1, "bag"))
    item = manager("GET", cost_url).json["items"][0]["id"]
    path = f"{cost_url}/items/{item}/match"
    other = Api(app)
    other.register("firm", "other@example.com")
    own = f"/projects/{other('POST', '/projects', PROJECT).json['id']}/cost"
    assert other("PUT", f"{own}/items/{item}/match", {"productId": 1, "factor": 1}).status_code == 404
    assert other("DELETE", f"{own}/items/{item}/match").status_code == 404
    assert other("GET", f"{own}?estimation=1").json["items"] == []
    assert seller("GET", cost_url).status_code == 403
    manager("POST", cost_url.replace("/cost", "/close"), {"reason": "Other"})
    assert manager("DELETE", path).status_code == 409
    assert manager("GET", cost_url).status_code == 200


# ---- Marketplace, seller profile, requirements ----


def test_marketplace_is_for_every_signed_in_user(app, manager, seller):
    seller("POST", "/products", CEMENT)
    for user in (manager, seller):
        assert [p["name"] for p in user("GET", "/marketplace").json] == [CEMENT["name"]]
    assert Api(app)("GET", "/marketplace").status_code == 401
    seller_id = manager("GET", "/marketplace").json[0]["seller"]["id"]
    profile = manager("GET", f"/sellers/{seller_id}")
    assert len(profile.json["products"]) == 1
    assert "shop@example.com" not in profile.text
    assert manager("GET", "/sellers/999999").status_code == 404


def add_requirement(app, *categories, status="open"):
    with app.app_context():
        requirement = Requirement(
            project_id=db.session.scalar(select(Project.id)), title="Phase 1", site_area="Tongi", status=status
        )
        for category in categories:
            requirement.items.append(
                RequirementItem(item_name=f"{category} item", category=category, quantity=5, unit="bag")
            )
        db.session.add(requirement)
        db.session.commit()
        return requirement.id


def test_sellers_see_only_their_kind_of_items(app, manager, seller):
    manager("POST", "/projects", PROJECT)
    both = add_requirement(app, "raw_material", "sanitaryware")
    add_requirement(app, "sanitaryware")
    add_requirement(app, "raw_material", status="closed")
    rows = seller("GET", "/requirements").json
    assert [row["id"] for row in rows] == [both]
    assert [item["name"] for item in rows[0]["items"]] == ["raw_material item"]
    assert manager("GET", "/requirements").status_code == 403


# ---- Messaging ----


@pytest.fixture
def chat(app, manager, seller):
    """A conversation the project manager started from a product."""
    code = manager("POST", "/projects", PROJECT).json["id"]
    seller("POST", "/products", CEMENT)
    product_id = manager("GET", "/marketplace").json[0]["id"]
    body = {"projectId": code, "productId": product_id, "body": "Is this available?"}
    started = manager("POST", "/conversations", body)
    assert started.status_code == 201
    return f"/conversations/{started.json['id']}", body


def test_messages_and_unread_counts(manager, seller, chat):
    path, _ = chat
    row = seller("GET", "/conversations").json[0]
    assert (row["with"], row["project"], row["unread"]) == ("Karim Traders", "Test Tower", 1)
    assert row["topic"] == f"Product: {CEMENT['name']}"
    assert row["last"]["mine"] is False and row["projectId"] is None
    assert manager("GET", "/conversations").json[0]["unread"] == 0

    # Opening the list of messages does not mark them as read by itself.
    seller("GET", f"{path}/messages")
    assert seller("GET", "/conversations").json[0]["unread"] == 1
    assert seller("POST", f"{path}/read").status_code == 204
    assert seller("GET", "/conversations").json[0]["unread"] == 0

    assert seller("POST", f"{path}/messages", {"body": " Yes "}).json["body"] == "Yes"
    assert manager("GET", "/conversations").json[0]["unread"] == 1
    messages = manager("GET", f"{path}/messages").json
    assert [(m["body"], m["mine"]) for m in messages] == [("Is this available?", True), ("Yes", False)]


def test_one_conversation_per_project_and_seller(app, manager, seller, chat):
    path, body = chat
    seller_id = manager("GET", "/conversations").json[0]["sellerId"]
    again = manager("POST", "/conversations", {"projectId": body["projectId"], "sellerId": seller_id, "body": "Hi"})
    assert path.endswith(f"/{again.json['id']}")
    requirement = add_requirement(app, "raw_material")
    reply = seller("POST", "/conversations", {"requirementId": requirement, "body": "I can supply this"})
    assert path.endswith(f"/{reply.json['id']}")
    assert len(manager("GET", "/conversations").json) == 1
    assert len(manager("GET", f"{path}/messages").json) == 3


def test_outsiders_cannot_read_or_write(app, chat):
    path, body = chat
    for kind in ("firm", "raw_material"):
        outsider = Api(app)
        outsider.register(kind, f"{kind}@example.com")
        assert outsider("GET", "/conversations").json == []
        assert outsider("GET", f"{path}/messages").status_code == 404
        assert outsider("POST", f"{path}/messages", {"body": "x"}).status_code == 404
        assert outsider("POST", f"{path}/read").status_code == 404
    assert Api(app)("GET", "/conversations").status_code == 401
    rival = Api(app)
    rival.register("firm", "rival@example.com")
    assert rival("POST", "/conversations", body).status_code == 404  # not their project


def test_starting_is_limited_to_valid_places(app, manager, seller):
    code = manager("POST", "/projects", PROJECT).json["id"]
    open_id = add_requirement(app, "sanitaryware")
    closed_id = add_requirement(app, "raw_material", status="closed")
    for requirement in (open_id, closed_id, 999999):
        assert seller("POST", "/conversations", {"requirementId": requirement, "body": "x"}).status_code == 404
    start = lambda **extra: manager("POST", "/conversations", {"projectId": code, "body": "x"} | extra).status_code
    assert start(productId=999999) == 404
    assert start(sellerId=999999) == 404
    assert start() == 400
    assert start(sellerId="1") == 400
    assert start(sellerId=10**30) == 400
    manager("POST", f"/projects/{code}/close", {"reason": "Other"})
    assert start(sellerId=1) == 409


@pytest.mark.parametrize("text", ["", "   ", "x" * 2001, None, 5, "a\x00b"])
def test_bad_messages(manager, chat, text):
    response = manager("POST", f"{chat[0]}/messages", {"body": text})
    assert response.status_code == 400 and "body" in response.json["fields"]


def test_deleting_a_product_keeps_the_conversation(manager, seller, chat):
    assert seller("DELETE", "/products/KT-CEM-001").status_code == 204
    assert len(manager("GET", f"{chat[0]}/messages").json) == 1
