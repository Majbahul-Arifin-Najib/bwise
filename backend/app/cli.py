"""Setup commands: flask init-db, flask import-sqlite, flask seed-demo."""
import re
import sqlite3
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import click
import psycopg
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy import inspect, select
from sqlalchemy import text as sql_text
from sqlalchemy.engine import make_url

from .auth import add_user, find_user
from .models import (
    DHAKA,
    Estimation,
    EstimationItem,
    Offer,
    OfferItem,
    ProductPrice,
    ProjectActivity,
    Requirement,
    RequirementItem,
    SellerReview,
    db,
    now,
)
from .products import add_product
from .projects import add_project
from .validation import MIN_PASSWORD

password_option = click.option(
    "--password",
    envvar="DEMO_PASSWORD",
    prompt="Password for the accounts this creates",
    hide_input=True,
    confirmation_prompt=True,
)


def check_password(password):
    if len(password) < MIN_PASSWORD:
        raise click.ClickException(f"Use a password of at least {MIN_PASSWORD} characters.")


def local_time(text):
    """Reads 'YYYY-MM-DD HH:MM[:SS]' as Dhaka time."""
    return datetime.fromisoformat(text).replace(tzinfo=DHAKA) if text else None


def register(app):
    app.cli.add_command(create_db)
    app.cli.add_command(init_db)
    app.cli.add_command(needs_demo)
    app.cli.add_command(import_sqlite)
    app.cli.add_command(seed_demo)
    app.cli.add_command(needs_more_demo)
    app.cli.add_command(seed_more_demo)
    app.cli.add_command(seed_reviews)


@click.command("create-db")
@with_appcontext
def create_db():
    """Create the PostgreSQL database named in DATABASE_URL if it does not exist."""
    url = make_url(current_app.config["SQLALCHEMY_DATABASE_URI"])
    if url.get_backend_name() == "sqlite":
        return
    settings = dict(
        host=url.host, port=url.port, user=url.username, password=url.password, connect_timeout=10, **url.query
    )
    try:
        psycopg.connect(dbname=url.database, **settings).close()
        return
    except psycopg.OperationalError as error:
        problem = error
    try:
        with psycopg.connect(dbname="postgres", autocommit=True, **settings) as connection:
            found = connection.execute("SELECT 1 FROM pg_database WHERE datname = %s", [url.database])
            if found.fetchone():
                raise click.ClickException(f"Cannot connect to the database: {problem}")
            connection.execute(psycopg.sql.SQL("CREATE DATABASE {}").format(psycopg.sql.Identifier(url.database)))
    except psycopg.Error as error:
        raise click.ClickException(f"Cannot connect to PostgreSQL: {error}")
    click.echo(f"Created the database {url.database}.")


@click.command("init-db")
@with_appcontext
def init_db():
    """Create any missing tables and optional columns. Existing data is left alone."""
    db.create_all()
    for name in add_missing_columns():
        click.echo(f"Added the column {name}.")
    click.echo("Tables are ready.")


def add_missing_columns():
    """Adds optional columns that newer code expects to tables made by older code, such as
    requirements.needed_by (Member-3). A required column cannot be added this way."""
    inspector = inspect(db.engine)
    tables = set(inspector.get_table_names())
    quote = db.engine.dialect.identifier_preparer.quote
    added = []
    with db.engine.begin() as connection:
        for table in db.metadata.sorted_tables:
            if table.name not in tables:
                continue
            existing = {column["name"] for column in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in existing:
                    continue
                if not column.nullable:
                    raise click.ClickException(
                        f"The table {table.name} needs the column {column.name}. Recreate the database."
                    )
                kind = column.type.compile(dialect=db.engine.dialect)
                connection.execute(sql_text(f"ALTER TABLE {quote(table.name)} ADD COLUMN {quote(column.name)} {kind}"))
                added.append(f"{table.name}.{column.name}")
    return added


# ---- Import of buildwise.db ----

PROJECT_TYPES = {"residential house": "Residential house", "commercial building": "Commercial"}


def split_location(text):
    """'Plot 104, Block D, Bashundhara R/A, Dhaka' to its address, area and district."""
    parts = [part.strip() for part in text.split(",")]
    if len(parts) < 2 or parts[-1] != "Dhaka":
        raise click.ClickException(f"Cannot read the location '{text}'. Expected '..., Area, Dhaka'.")
    return {
        "address": ", ".join(parts[:-2]),
        "area": parts[-2],
        "district": "Dhaka",
        "division": "Dhaka",
    }


@click.command("import-sqlite")
@with_appcontext
@click.argument("path", type=click.Path(exists=True, dir_okay=False))
@password_option
def import_sqlite(path, password):
    """Copy the data in buildwise.db into PostgreSQL. The file itself is not changed."""
    check_password(password)
    source = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    source.row_factory = sqlite3.Row
    rows = lambda table: source.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()

    sellers = rows("sellers")
    if any(find_user(seller["email"]) for seller in sellers):
        raise click.ClickException("This file was already imported.")

    for row in sellers:
        add_user(
            {
                "name": row["shop_name"],
                "email": row["email"].lower(),
                "account_type": row["seller_type"],
                "area": row["area"],
                "shop_address": row["shop_address"],
            },
            password,
            owner_name=row["owner_name"],
            phone=row["phone"],
            latitude=row["latitude"],
            longitude=row["longitude"],
            rating=row["rating"],
        )

    # The file has manager names but no accounts, so each one gets a sample account.
    managers, projects, estimations, requirements = {}, {}, {}, {}
    for row in rows("projects"):
        name = row["manager_name"]
        if name not in managers:
            slug = re.sub(r"[^a-z0-9]+", ".", name.lower()).strip(".")
            managers[name] = add_user(
                {"name": name, "email": f"{slug}@buildwise.example", "account_type": "firm"},
                password,
            )
            db.session.flush()
        start = date.fromisoformat(row["start_date"])
        started = start <= datetime.now(DHAKA).date()
        values = {
            "name": row["name"],
            "project_type": PROJECT_TYPES.get(row["project_type"], "Other"),
            "planned_budget": row["planned_budget"],
            "start_date": start,
            "end_date": date.fromisoformat(row["end_date"]),
            "status": "In Progress" if started else "Planning",
            **split_location(row["site_location"]),
        }
        projects[row["id"]] = add_project(
            managers[name], values, site_lat=row["site_lat"], site_lng=row["site_lng"]
        )

    for row in rows("estimations"):
        estimations[row["id"]] = Estimation(
            project_id=projects[row["project_id"]].id,
            title=row["title"],
            status=row["status"],
            created_at=local_time(row["created_at"]),
        )
    db.session.add_all(estimations.values())
    db.session.flush()

    for row in rows("requirements"):
        estimation = estimations.get(row["estimation_id"])
        requirements[row["id"]] = Requirement(
            project_id=projects[row["project_id"]].id,
            estimation_id=estimation.id if estimation else None,
            title=row["title"],
            site_area=row["site_area"],
            site_lat=row["site_lat"],
            site_lng=row["site_lng"],
            description=row["description"],
            status=row["status"],
            closure_reason=row["closure_reason"],
            published_at=local_time(row["published_at"]),
            closed_at=local_time(row["closed_at"]),
        )
    db.session.add_all(requirements.values())
    db.session.flush()

    item = lambda row: {key: row[key] for key in ("item_name", "category", "quantity", "unit")}
    for row in rows("estimation_items"):
        db.session.add(
            EstimationItem(estimation_id=estimations[row["estimation_id"]].id, **item(row))
        )
    for row in rows("requirement_items"):
        db.session.add(
            RequirementItem(requirement_id=requirements[row["requirement_id"]].id, **item(row))
        )
    db.session.commit()

    click.echo(
        f"Imported {len(sellers)} sellers, {len(projects)} projects, "
        f"{len(estimations)} estimations and {len(requirements)} requirements."
    )
    click.echo("Project manager logins:")
    for user in managers.values():
        click.echo(f"  {user.email}")
    source.close()


# ---- Sample data from the Figma screens ----

DEMO_USERS = [
    {"name": "Rahman Builders Ltd.", "email": "rahman@buildwise.example", "account_type": "firm"},
    {"name": "Nusrat J.", "email": "nusrat@buildwise.example", "account_type": "individual"},
    {
        "name": "Karim Traders",
        "email": "karim@buildwise.example",
        "account_type": "raw_material",
        "area": "Mirpur 10",
        "shop_address": "Mirpur 10, Dhaka",
    },
]

DEMO_PRODUCTS = [
    ("Shah Special Cement (50 kg)", "Cement", "Shah Cement", "Bag", 540, "In stock", 1200, "2026-11-09 10:42"),
    ("Bashundhara Cement (50 kg)", "Cement", "Bashundhara", "Bag", 520, "In stock", 850, "2026-10-21 12:00"),
    ("BSRM Xtreme 500W Rod (12 mm)", "Steel Rod", "BSRM", "Ton", 98500, "Low stock", 3, "2026-11-06 12:00"),
    ("KSRM 500W Rod (16 mm)", "Steel Rod", "KSRM", "Ton", 96000, "In stock", 12, "2026-11-06 12:00"),
    ("First Class Auto Brick", "Bricks", "Generic", "Piece", 13, "In stock", 50000, "2026-11-03 12:00"),
    ("Sylhet Sand (coarse)", "Sand", "Generic", "Cft", 58, "In stock", 6000, "2026-10-28 12:00"),
    ("Local Sand (fine)", "Sand", "Generic", "Cft", 22, "In stock", 9500, "2026-10-28 12:00"),
    ("Stone Chips (3/4 inch)", "Stone", "Generic", "Cft", 215, "Out of stock", None, "2026-10-15 12:00"),
]
DEMO_ESTIMATION = [
    ("Portland Cement (50 kg)", "raw_material", 1200, "bag"),
    ("Deformed Steel Rod (16 mm)", "raw_material", 18.5, "ton"),
    ("Steel Rod (12 mm)", "raw_material", 4000, "kg"),
    ("First Class Bricks", "raw_material", 60000, "piece"),
    ("Coarse Sand", "raw_material", 3500, "cft"),
    ("Stone Chips (3/4 inch)", "raw_material", 2800, "cft"),
    ("Ceramic Wash Basin", "sanitaryware", 6, "piece"),
]
DEMO_PRICE_HISTORY = [(520, "2026-10-21 16:05"), (530, "2026-10-02 11:30"), (515, "2026-09-12 09:15")]


@click.command("needs-demo")
@with_appcontext
def needs_demo():
    """Print yes if the sample accounts have not been added."""
    click.echo("no" if any(find_user(user["email"]) for user in DEMO_USERS) else "yes")


@click.command("seed-demo")
@with_appcontext
@password_option
def seed_demo(password):
    """Add the sample accounts, project and products shown in the Figma screens."""
    check_password(password)
    if any(find_user(user["email"]) for user in DEMO_USERS):
        raise click.ClickException("The sample data was already added.")
    firm, _, shop = [add_user(user, password) for user in DEMO_USERS]
    db.session.flush()

    project = add_project(
        firm,
        {
            "name": "Dhanmondi Residence",
            "project_type": "Residential house",
            "division": "Dhaka",
            "district": "Dhaka",
            "area": "Dhanmondi",
            "address": "House 24, Road 7, Dhanmondi R/A",
            "planned_budget": 8500000,
            "status": "In Progress",
            "start_date": date(2026, 1, 15),
            "end_date": date(2027, 6, 30),
        },
        at=local_time("2026-01-10 12:00"),
    )
    project.budget_updated_at = local_time("2026-10-18 12:00")
    project.updated_at = local_time("2026-11-02 16:15")
    for kind, text, at in [
        ("edit", "Expected end date changed to 30 Jun 2027", "2026-03-03 12:00"),
        ("edit", "Planned budget updated to BDT 85,00,000", "2026-10-18 12:00"),
        ("status", "Status changed from Planning to In Progress", "2026-11-02 16:15"),
    ]:
        project.activity.append(ProjectActivity(kind=kind, text=text, at=local_time(at)))

    keys = ("name", "category", "brand", "unit", "price", "stock", "quantity")
    for index, row in enumerate(DEMO_PRODUCTS):
        product = add_product(shop.seller, dict(zip(keys, row)), at=local_time(row[-1]))
        if index == 0:
            for price, at in DEMO_PRICE_HISTORY:
                product.prices.append(ProductPrice(price=price, at=local_time(at)))

    # Not in the Figma screens: something for the expected cost and messages pages to show.
    estimation = Estimation(project_id=project.id, title="Structure and bathrooms", status="published")
    requirement = Requirement(
        project_id=project.id,
        title="Dhanmondi Residence - first purchase",
        site_area=project.area,
        description="Materials for the ground floor structure and bathrooms.",
    )
    db.session.add_all([estimation, requirement])
    db.session.flush()
    requirement.estimation_id = estimation.id
    for name, category, quantity, unit in DEMO_ESTIMATION:
        item = {"item_name": name, "category": category, "quantity": quantity, "unit": unit}
        db.session.add(EstimationItem(estimation_id=estimation.id, **item))
        requirement.items.append(RequirementItem(**item))
    db.session.commit()
    add_more_demo(password)

    click.echo("Sample logins:")
    for user in DEMO_USERS + MORE_USERS:
        click.echo(f"  {user['email']}")


# ---- Sample data for Member-2's features: price comparison and offers ----

MORE_USERS = [
    {
        "name": "Uttara Building Supplies",
        "email": "uttara@buildwise.example",
        "account_type": "raw_material",
        "area": "Uttara",
        "shop_address": "Sector 7, Uttara, Dhaka",
    },
    {
        "name": "Banani Sanitary House",
        "email": "banani@buildwise.example",
        "account_type": "sanitaryware",
        "area": "Banani",
        "shop_address": "Road 11, Banani, Dhaka",
    },
]
MORE_LOCATIONS = {
    "uttara@buildwise.example": (23.8687, 90.3990),
    "banani@buildwise.example": (23.7937, 90.4066),
}
# The same products Karim Traders sells, at other prices, so they can be compared.
MORE_PRODUCTS = {
    "uttara@buildwise.example": [
        ("Shah Special Cement (50 kg)", "Cement", "Shah Cement", "Bag", 530, "In stock", 900),
        ("Bashundhara Cement (50 kg)", "Cement", "Bashundhara", "Bag", 525, "In stock", 600),
        ("BSRM Xtreme 500W Rod (12 mm)", "Steel Rod", "BSRM", "Ton", 97500, "In stock", 8),
        ("Sylhet Sand (coarse)", "Sand", "Generic", "Cft", 55, "In stock", 4000),
        ("First Class Auto Brick", "Bricks", "Generic", "Piece", 12.5, "Low stock", 15000),
    ],
    "banani@buildwise.example": [
        ("RAK Ceramic Wash Basin", "Basin", "RAK", "Piece", 4800, "In stock", 25),
        ("Stella Wall-hung Commode", "Commode", "Stella", "Piece", 14500, "In stock", 10),
        ("Basin Mixer Tap (chrome)", "Tap", "Hatim", "Piece", 2200, "In stock", 40),
    ],
}


@click.command("needs-more-demo")
@with_appcontext
def needs_more_demo():
    """Print yes if the sample sellers for price comparison and offers have not been added."""
    click.echo("no" if any(find_user(user["email"]) for user in MORE_USERS) else "yes")


@click.command("seed-more-demo")
@with_appcontext
@password_option
def seed_more_demo(password):
    """Add two more sample sellers, their products and an offer on the sample requirement."""
    check_password(password)
    if any(find_user(user["email"]) for user in MORE_USERS):
        raise click.ClickException("These sample sellers were already added.")
    add_more_demo(password)
    click.echo("Sample logins added:")
    for user in MORE_USERS:
        click.echo(f"  {user['email']}")


def add_more_demo(password):
    keys = ("name", "category", "brand", "unit", "price", "stock", "quantity")
    shops = {}
    for user in MORE_USERS:
        # Coordinates of the shop, for the nearby sellers map (feature 2.3).
        latitude, longitude = MORE_LOCATIONS[user["email"]]
        shops[user["email"]] = add_user(user, password, latitude=latitude, longitude=longitude).seller
    db.session.flush()
    for email, rows in MORE_PRODUCTS.items():
        for row in rows:
            add_product(shops[email], dict(zip(keys, row)), at=local_time("2026-11-20 10:00"))

    # An offer from Karim Traders waiting for Rahman Builders, if both sample accounts exist.
    karim = find_user("karim@buildwise.example")
    requirement = db.session.scalar(
        db.select(Requirement).where(Requirement.title == "Dhanmondi Residence - first purchase")
    )
    if karim and karim.seller and requirement and requirement.status == "open":
        prices = {"Portland Cement (50 kg)": 535, "First Class Bricks": 12.8, "Coarse Sand": 56}
        offer = Offer(
            requirement_id=requirement.id,
            seller_id=karim.seller.id,
            delivery_days=5,
            valid_until=datetime.now(DHAKA).date() + timedelta(days=30),
            note="Price includes delivery to the site in Dhanmondi.",
            status="pending",
        )
        for item in requirement.items:
            if item.item_name in prices:
                offer.items.append(
                    OfferItem(
                        requirement_item_id=item.id,
                        item_name=item.item_name,
                        category=item.category,
                        quantity=item.quantity,
                        unit=item.unit,
                        unit_price=prices[item.item_name],
                    )
                )
        offer.total = sum(round(Decimal(str(i.quantity)) * Decimal(str(i.unit_price)), 2) for i in offer.items)
        db.session.add(offer)
    db.session.commit()


# ---- Sample data for Member-3's features: seller reviews and best sellers (3.6) ----

DEMO_REVIEWS = [
    # (seller email, reviewer email, stars, comment)
    ("karim@buildwise.example", "rahman@buildwise.example", 5, "Cement and rods arrived on time and matched the order."),
    ("karim@buildwise.example", "nusrat@buildwise.example", 4, "Good prices. Delivery took a day longer than promised."),
    ("uttara@buildwise.example", "rahman@buildwise.example", 4, "Fair prices for sand and bricks."),
    ("banani@buildwise.example", "nusrat@buildwise.example", 5, "Genuine RAK fittings and helpful staff."),
    ("banani@buildwise.example", "rahman@buildwise.example", 4, "Good range of basins and commodes."),
    ("merul.luxury@yahoo.com", "rahman@buildwise.example", 5, "Premium fittings, well packed."),
    ("euro.sanitary@hotmail.com", "nusrat@buildwise.example", 4, "Nice bathroom accessories."),
    ("rafiq.steel@gmail.com", "nusrat@buildwise.example", 5, "Reliable steel and cement supplier."),
]


@click.command("seed-reviews")
@with_appcontext
def seed_reviews():
    """Add sample seller reviews, if there are no reviews yet. Accounts that do not exist are skipped."""
    if db.session.scalar(select(SellerReview.id).limit(1)) is not None:
        click.echo("Reviews are already there.")
        return
    added = 0
    for seller_email, reviewer_email, rating, comment in DEMO_REVIEWS:
        seller, reviewer = find_user(seller_email), find_user(reviewer_email)
        if seller is None or seller.seller is None or reviewer is None or reviewer.is_seller:
            continue
        at = now()
        db.session.add(
            SellerReview(
                seller_id=seller.seller.id, reviewer_id=reviewer.id, rating=rating, comment=comment,
                created_at=at, updated_at=at,
            )
        )
        added += 1
    db.session.commit()
    click.echo(f"Added {added} sample review{'' if added == 1 else 's'}.")
