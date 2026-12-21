"""Run with TEST_DATABASE_URL set to an empty PostgreSQL database whose name ends in _test.

Every table in that database is dropped and recreated.
"""
import os
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app import create_app
from app.models import EstimationItem, Project, Requirement, RequirementItem, Seller, User, db
from app.projects import format_bdt

URL = os.environ.get("TEST_DATABASE_URL", "")
PASSWORD = "correct horse battery"
SQLITE_FILE = Path(__file__).resolve().parents[2] / "bwise.db"
PROJECT = {
    "name": "Test Tower",
    "type": "Commercial",
    "division": "Dhaka",
    "district": "Gazipur",
    "area": "Tongi",
    "address": "",
    "budget": 1500000,
    "status": "Planning",
    "startDate": "2026-12-01",
    "endDate": "2027-12-01",
}
PRODUCT = {
    "name": "Red Brick",
    "category": "Bricks",
    "brand": "Generic",
    "unit": "Piece",
    "price": 14.5,
    "stock": "In stock",
    "quantity": 100000,
}


@pytest.fixture
def app():
    if not URL.split("?")[0].endswith("_test"):
        pytest.skip("TEST_DATABASE_URL must name a database ending in _test")
    app = create_app({"DATABASE_URL": URL, "SECRET_KEY": "test", "TESTING": True})
    with app.app_context():
        db.drop_all()
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


class Api:
    def __init__(self, app):
        self.client = app.test_client()

    def __call__(self, method, path, body=None):
        headers = {"X-Requested-With": "fetch"}
        return self.client.open("/api" + path, method=method, json=body, headers=headers)

    def register(self, account_type, email, name="Karim Traders"):
        body = {"accountType": account_type, "email": email, "name": name, "password": PASSWORD}
        return self("POST", "/auth/register", body | {"area": "Mirpur", "shopAddress": "Road 1"})


@pytest.fixture
def manager(app):
    api = Api(app)
    assert api.register("firm", "pm@example.com").status_code == 201
    return api


@pytest.fixture
def seller(app):
    api = Api(app)
    assert api.register("raw_material", "shop@example.com").status_code == 201
    return api


# ---- Accounts ----


def test_register_login_logout(app):
    api = Api(app)
    assert api("GET", "/auth/me").json is None
    assert api.register("firm", "PM@Example.com").json["role"] == "project_manager"
    assert api("GET", "/auth/me").json["email"] == "pm@example.com"
    assert api("POST", "/auth/logout").status_code == 204
    assert api("GET", "/auth/me").json is None
    assert api("GET", "/projects").status_code == 401
    wrong = api("POST", "/auth/login", {"email": "pm@example.com", "password": "nope nope"})
    unknown = api("POST", "/auth/login", {"email": "x@example.com", "password": "nope nope"})
    assert wrong.status_code == unknown.status_code == 401 and wrong.json == unknown.json
    assert api("POST", "/auth/login", {"email": "Pm@example.com", "password": PASSWORD}).status_code == 200


def test_password_is_hashed_and_never_returned(app, manager):
    with app.app_context():
        assert PASSWORD not in db.session.scalar(select(User.password_hash))
    assert "password" not in manager("GET", "/auth/me").text.lower()


def test_duplicate_email_is_rejected(app, manager):
    response = Api(app).register("firm", "PM@EXAMPLE.COM")
    assert response.status_code == 409 and "email" in response.json["fields"]


@pytest.mark.parametrize(
    "change, field",
    [
        ({"email": "bad"}, "email"),
        ({"password": "short"}, "password"),
        ({"password": "x" * 129}, "password"),
        ({"name": "  "}, "name"),
        ({"accountType": "admin"}, "accountType"),
        ({"accountType": ["firm"]}, "accountType"),
        ({"area": ""}, "area"),
        ({"shopAddress": ""}, "shopAddress"),
    ],
)
def test_registration_errors(app, change, field):
    body = {
        "accountType": "sanitaryware",
        "email": "a@example.com",
        "name": "Shop",
        "password": PASSWORD,
        "area": "Mirpur",
        "shopAddress": "Road 1",
    }
    response = Api(app)("POST", "/auth/register", body | change)
    assert response.status_code == 400 and field in response.json["fields"]


def test_writes_need_the_custom_header(app, manager):
    assert manager.client.post("/api/projects", json=PROJECT).status_code == 403


def test_roles_are_kept_apart(manager, seller):
    assert manager("GET", "/products").status_code == 403
    assert seller("GET", "/projects").status_code == 403
    assert seller("POST", "/projects", PROJECT).status_code == 403


# ---- Projects ----


def test_project_lifecycle(manager):
    created = manager("POST", "/projects", PROJECT)
    assert created.status_code == 201
    path = f"/projects/{created.json['id']}"
    assert created.json["activity"][0]["text"] == "Project created"

    same = manager("PUT", path, PROJECT)
    assert len(same.json["activity"]) == 1

    update = PROJECT | {"budget": 9000000, "status": "In Progress"}
    texts = [entry["text"] for entry in manager("PUT", path, update).json["activity"]]
    assert texts[:2] == ["Status changed from Planning to In Progress", "Planned budget updated to BDT 90,00,000"]

    closed = manager("POST", f"{path}/close", {"reason": "Other", "note": "Sold"})
    assert closed.json["status"] == "Closed"
    assert closed.json["activity"][0]["text"] == "Project closed: Other (Sold)"
    assert manager("PUT", path, PROJECT).status_code == 409
    assert manager("POST", f"{path}/close", {"reason": "Other"}).status_code == 409


def test_project_codes_count_up_per_owner(app, manager):
    codes = [manager("POST", "/projects", PROJECT).json["id"] for _ in range(2)]
    assert [code[-3:] for code in codes] == ["001", "002"]
    other = Api(app)
    other.register("individual", "other@example.com")
    assert other("GET", "/projects").json == []
    assert other("PUT", f"/projects/{codes[0]}", PROJECT).status_code == 404
    assert other("POST", "/projects", PROJECT).json["id"][-3:] == "001"


@pytest.mark.parametrize(
    "change, field",
    [
        ({"name": ""}, "name"),
        ({"name": "x" * 101}, "name"),
        ({"name": "a\x00b"}, "name"),
        ({"type": "Castle"}, "type"),
        ({"division": "Atlantis"}, "division"),
        ({"district": "Sylhet"}, "district"),
        ({"area": None}, "area"),
        ({"budget": 0}, "budget"),
        ({"budget": -1}, "budget"),
        ({"budget": 1.234}, "budget"),
        ({"budget": "100"}, "budget"),
        ({"budget": True}, "budget"),
        ({"budget": float("nan")}, "budget"),
        ({"budget": 1e15}, "budget"),
        ({"status": "Closed"}, "status"),
        ({"startDate": "2026-02-31"}, "startDate"),
        ({"endDate": "2026-12-01"}, "endDate"),
    ],
)
def test_project_errors(manager, change, field):
    response = manager("POST", "/projects", PROJECT | change)
    assert response.status_code == 400 and field in response.json["fields"]


def test_bad_json(manager):
    headers = {"X-Requested-With": "fetch"}
    for data in ("{", "[]", "null"):
        response = manager.client.post(
            "/api/projects", data=data, headers=headers, content_type="application/json"
        )
        assert response.status_code == 400


@pytest.mark.parametrize(
    "amount, text",
    [(5, "5"), (540, "540"), (98500, "98,500"), (8500000, "85,00,000"), (104100000, "10,41,00,000"), (14.5, "14.5")],
)
def test_format_bdt(amount, text):
    assert format_bdt(amount) == f"BDT {text}"


def test_closing_a_project_closes_its_open_requirements(app, manager):
    code = manager("POST", "/projects", PROJECT).json["id"]
    with app.app_context():
        project_id = db.session.scalar(select(Project.id))
        for status, reason in (("open", None), ("closed", "Arranged")):
            db.session.add(
                Requirement(project_id=project_id, title="T", site_area="A", status=status, closure_reason=reason)
            )
        db.session.commit()
    manager("POST", f"/projects/{code}/close", {"reason": "Other"})
    with app.app_context():
        rows = db.session.execute(
            select(Requirement.status, Requirement.closure_reason).order_by(Requirement.id)
        ).all()
        assert [tuple(row) for row in rows] == [("closed", "Project closed"), ("closed", "Arranged")]


# ---- Products ----


def test_product_lifecycle(seller):
    created = seller("POST", "/products", PRODUCT)
    assert created.status_code == 201 and created.json["id"] == "KT-BRK-001"
    assert created.json["price"] == 14.5

    path = "/products/KT-BRK-001"
    changed = seller("PUT", path, PRODUCT | {"price": 15, "quantity": None})
    assert [entry["price"] for entry in changed.json["priceHistory"]] == [15, 14.5]
    renamed = seller("PUT", path, PRODUCT | {"price": 15, "name": "Brick"})
    assert len(renamed.json["priceHistory"]) == 2

    assert seller("DELETE", path).status_code == 204
    assert seller("GET", "/products").json == []
    assert seller("DELETE", path).status_code == 404


@pytest.mark.parametrize(
    "change, field",
    [
        ({"category": "Basin"}, "category"),
        ({"unit": "Litre"}, "unit"),
        ({"price": 0}, "price"),
        ({"brand": ""}, "brand"),
        ({"stock": "Maybe"}, "stock"),
        ({"quantity": -1}, "quantity"),
        ({"quantity": 2.5}, "quantity"),
        ({"quantity": "5"}, "quantity"),
    ],
)
def test_product_errors(seller, change, field):
    response = seller("POST", "/products", PRODUCT | change)
    assert response.status_code == 400 and field in response.json["fields"]


def test_sanitaryware_sellers_have_their_own_categories(app):
    api = Api(app)
    api.register("sanitaryware", "bath@example.com", "Bath House")
    assert api("POST", "/products", PRODUCT).status_code == 400
    assert api("POST", "/products", PRODUCT | {"category": "Basin"}).json["id"] == "BH-BSN-001"


def test_sellers_cannot_touch_each_others_products(app, seller):
    seller("POST", "/products", PRODUCT)
    other = Api(app)
    other.register("raw_material", "rival@example.com")
    assert other("GET", "/products").json == []
    assert other("PUT", "/products/KT-BRK-001", PRODUCT).status_code == 404
    assert other("DELETE", "/products/KT-BRK-001").status_code == 404


# ---- Commands ----


def test_seed_demo(app):
    run = app.test_cli_runner().invoke
    assert run(args=["seed-demo", "--password", PASSWORD]).exit_code == 0
    assert run(args=["seed-demo", "--password", PASSWORD]).exit_code != 0
    api = Api(app)
    api("POST", "/auth/login", {"email": "karim@buildwise.example", "password": PASSWORD})
    products = {product["id"]: product for product in api("GET", "/products").json}
    assert len(products) == 8
    assert [entry["price"] for entry in products["KT-CEM-001"]["priceHistory"]] == [540, 520, 530, 515]


@pytest.mark.skipif(not SQLITE_FILE.exists(), reason="buildwise.db is not here")
def test_import_sqlite(app):
    before = SQLITE_FILE.read_bytes()
    run = app.test_cli_runner().invoke
    args = ["import-sqlite", str(SQLITE_FILE), "--password", PASSWORD]
    result = run(args=args)
    assert result.exit_code == 0, result.output
    assert run(args=args).exit_code != 0
    assert SQLITE_FILE.read_bytes() == before
    with app.app_context():
        count = lambda model: db.session.scalar(select(func.count()).select_from(model))
        assert [count(m) for m in (Seller, Project, Requirement, EstimationItem, RequirementItem)] == [9, 3, 5, 11, 21]
        villa = db.session.scalar(select(Project).where(Project.name.like("Bashundhara%")))
        assert (villa.address, villa.area, villa.site_lat) == ("Plot 104, Block D", "Bashundhara R/A", 23.8152)
