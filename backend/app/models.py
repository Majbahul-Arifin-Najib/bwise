from datetime import date, datetime, timedelta, timezone

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# Bangladesh has no daylight saving, so a fixed offset is enough.
DHAKA = timezone(timedelta(hours=6))


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)

Timestamp = db.DateTime(timezone=True)


def now():
    return datetime.now(DHAKA)


def local_iso(value):
    return value.astimezone(DHAKA).strftime("%Y-%m-%dT%H:%M")


def plain_number(value):
    if value is None:
        return None
    return int(value) if value == int(value) else float(value)


class User(db.Model):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("account_type IN ('individual', 'firm', 'raw_material', 'sanitaryware')"),
        Index("users_email_key", text("lower(email)"), unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(Text)
    account_type: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(Timestamp, default=now)

    seller: Mapped["Seller | None"] = relationship(back_populates="user", cascade="all, delete-orphan")

    @property
    def is_seller(self):
        return self.account_type in ("raw_material", "sanitaryware")

    def to_json(self):
        return {
            "name": self.name,
            "email": self.email,
            "accountType": self.account_type,
            "role": "seller" if self.is_seller else "project_manager",
            "area": self.seller.area if self.seller else None,
        }


class Seller(db.Model):
    """Shop details for a seller account. Columns follow the original buildwise.db table."""

    __tablename__ = "sellers"
    __table_args__ = (CheckConstraint("seller_type IN ('raw_material', 'sanitaryware')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    shop_name: Mapped[str] = mapped_column(String(100))
    seller_type: Mapped[str] = mapped_column(String(20))
    owner_name: Mapped[str | None] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str] = mapped_column(String(254))
    shop_address: Mapped[str] = mapped_column(String(200))
    area: Mapped[str] = mapped_column(String(100))
    latitude: Mapped[float | None]
    longitude: Mapped[float | None]
    rating: Mapped[float | None]

    user: Mapped[User] = relationship(back_populates="seller")


class Project(db.Model):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("owner_id", "code"),
        CheckConstraint("planned_budget > 0"),
        CheckConstraint("end_date > start_date"),
        CheckConstraint("status IN ('Planning', 'In Progress', 'On Hold', 'Completed', 'Closed')"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(100))
    project_type: Mapped[str] = mapped_column(String(40))
    division: Mapped[str] = mapped_column(String(40))
    district: Mapped[str] = mapped_column(String(40))
    area: Mapped[str] = mapped_column(String(100))
    address: Mapped[str] = mapped_column(String(200), default="")
    site_lat: Mapped[float | None]
    site_lng: Mapped[float | None]
    planned_budget: Mapped[float] = mapped_column(Numeric(14, 2))
    budget_updated_at: Mapped[datetime] = mapped_column(Timestamp, default=now)
    start_date: Mapped[date]
    end_date: Mapped[date]
    status: Mapped[str] = mapped_column(String(20))
    close_reason: Mapped[str | None] = mapped_column(String(60))
    close_note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(Timestamp, default=now)
    updated_at: Mapped[datetime] = mapped_column(Timestamp, default=now)

    owner: Mapped[User] = relationship()
    activity: Mapped[list["ProjectActivity"]] = relationship(
        cascade="all, delete-orphan",
        order_by="ProjectActivity.at.desc(), ProjectActivity.id.desc()",
    )

    def log(self, kind, text, at):
        self.activity.append(ProjectActivity(kind=kind, text=text, at=at))

    def to_json(self):
        return {
            "id": self.code,
            "name": self.name,
            "type": self.project_type,
            "division": self.division,
            "district": self.district,
            "area": self.area,
            "address": self.address,
            "budget": plain_number(self.planned_budget),
            "budgetUpdatedAt": local_iso(self.budget_updated_at),
            "status": self.status,
            "startDate": self.start_date.isoformat(),
            "endDate": self.end_date.isoformat(),
            "createdAt": local_iso(self.created_at),
            "updatedAt": local_iso(self.updated_at),
            "activity": [
                {"kind": entry.kind, "text": entry.text, "at": local_iso(entry.at)}
                for entry in self.activity
            ],
        }


class ProjectActivity(db.Model):
    __tablename__ = "project_activity"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(Timestamp, default=now)


class Product(db.Model):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("seller_id", "sku"),
        CheckConstraint("price > 0"),
        CheckConstraint("quantity >= 0"),
        CheckConstraint("stock IN ('In stock', 'Low stock', 'Out of stock')"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    seller_id: Mapped[int] = mapped_column(ForeignKey("sellers.id", ondelete="CASCADE"), index=True)
    sku: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(40))
    brand: Mapped[str] = mapped_column(String(100))
    unit: Mapped[str] = mapped_column(String(20))
    price: Mapped[float] = mapped_column(Numeric(14, 2))
    stock: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[int | None] = mapped_column(db.BigInteger)
    updated_at: Mapped[datetime] = mapped_column(Timestamp, default=now)

    seller: Mapped[Seller] = relationship()
    prices: Mapped[list["ProductPrice"]] = relationship(
        cascade="all, delete-orphan",
        order_by="ProductPrice.at.desc(), ProductPrice.id.desc()",
    )

    def to_json(self):
        return {
            "id": self.sku,
            "name": self.name,
            "category": self.category,
            "brand": self.brand,
            "unit": self.unit,
            "price": plain_number(self.price),
            "stock": self.stock,
            "quantity": self.quantity,
            "updatedAt": local_iso(self.updated_at),
            "priceHistory": [
                {"price": plain_number(entry.price), "at": local_iso(entry.at)}
                for entry in self.prices
            ],
        }


class ProductPrice(db.Model):
    __tablename__ = "product_prices"

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    price: Mapped[float] = mapped_column(Numeric(14, 2))
    at: Mapped[datetime] = mapped_column(Timestamp, default=now)


# The four tables below follow the ones in buildwise.db.


class Estimation(db.Model):
    __tablename__ = "estimations"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="saved")
    created_at: Mapped[datetime] = mapped_column(Timestamp, default=now)


class EstimationItem(db.Model):
    __tablename__ = "estimation_items"
    __table_args__ = (CheckConstraint("category IN ('raw_material', 'sanitaryware')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    estimation_id: Mapped[int] = mapped_column(
        ForeignKey("estimations.id", ondelete="CASCADE"), index=True
    )
    item_name: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[float] = mapped_column(Numeric(14, 3))
    unit: Mapped[str] = mapped_column(String(20))

    match: Mapped["ItemMatch | None"] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )

    def to_json(self):
        return {
            "id": self.id,
            "name": self.item_name,
            "category": self.category,
            "quantity": plain_number(self.quantity),
            "unit": self.unit,
        }


class ItemMatch(db.Model):
    """A product the user picked by hand for an estimation item."""

    __tablename__ = "item_matches"
    __table_args__ = (CheckConstraint("factor > 0"),)

    item_id: Mapped[int] = mapped_column(
        ForeignKey("estimation_items.id", ondelete="CASCADE"), primary_key=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    # How many of the product's units make one of the item's units.
    factor: Mapped[float] = mapped_column(Numeric(18, 6))

    product: Mapped[Product] = relationship()


class Requirement(db.Model):
    __tablename__ = "requirements"
    __table_args__ = (CheckConstraint("status IN ('open', 'closed')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    estimation_id: Mapped[int | None] = mapped_column(ForeignKey("estimations.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(Text)
    site_area: Mapped[str] = mapped_column(Text)
    site_lat: Mapped[float | None]
    site_lng: Mapped[float | None]
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    closure_reason: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime] = mapped_column(Timestamp, default=now)
    closed_at: Mapped[datetime | None] = mapped_column(Timestamp)
    # Member-3 (1.3): the date the materials are needed on site. Optional.
    needed_by: Mapped[date | None]

    items: Mapped[list["RequirementItem"]] = relationship(
        cascade="all, delete-orphan", order_by="RequirementItem.id"
    )
    project: Mapped[Project] = relationship()


class RequirementItem(db.Model):
    __tablename__ = "requirement_items"
    __table_args__ = (CheckConstraint("category IN ('raw_material', 'sanitaryware')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("requirements.id", ondelete="CASCADE"), index=True
    )
    item_name: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[float] = mapped_column(Numeric(14, 3))
    unit: Mapped[str] = mapped_column(String(20))


class Conversation(db.Model):
    __tablename__ = "conversations"
    __table_args__ = (UniqueConstraint("project_id", "seller_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    seller_id: Mapped[int] = mapped_column(ForeignKey("sellers.id", ondelete="CASCADE"), index=True)
    # What it was last started from, such as "Product: Shah Special Cement".
    topic: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(Timestamp, default=now)

    project: Mapped[Project] = relationship()
    seller: Mapped[Seller] = relationship()


class Message(db.Model):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    body: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(Timestamp, default=now)
    read_at: Mapped[datetime | None] = mapped_column(Timestamp)


# ---- Member-2: price offers and orders (3.4), budget suggestions (3.3) ----


class Offer(db.Model):
    """A seller's price offer against a published requirement.

    status: pending (waiting for the project manager) | countered (waiting for the seller)
    | accepted | rejected | withdrawn. A seller has at most one open offer per requirement.
    """

    __tablename__ = "offers"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'countered', 'accepted', 'rejected', 'withdrawn')"),
        CheckConstraint("total > 0"),
        CheckConstraint("delivery_days > 0"),
        CheckConstraint("counter_total IS NULL OR counter_total > 0"),
        Index(
            "offers_one_open_per_seller",
            "requirement_id",
            "seller_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'countered')"),
            sqlite_where=text("status IN ('pending', 'countered')"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # RESTRICT: a requirement with offers is closed, never deleted, so orders and sales history stay.
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("requirements.id", ondelete="RESTRICT"), index=True
    )
    seller_id: Mapped[int] = mapped_column(ForeignKey("sellers.id", ondelete="CASCADE"), index=True)
    total: Mapped[float] = mapped_column(Numeric(18, 2))
    delivery_days: Mapped[int]
    valid_until: Mapped[date]
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    counter_total: Mapped[float | None] = mapped_column(Numeric(18, 2))
    counter_note: Mapped[str | None] = mapped_column(Text)
    decision_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp, default=now)
    updated_at: Mapped[datetime] = mapped_column(Timestamp, default=now)

    requirement: Mapped[Requirement] = relationship()
    seller: Mapped[Seller] = relationship()
    items: Mapped[list["OfferItem"]] = relationship(
        cascade="all, delete-orphan", order_by="OfferItem.id"
    )
    order: Mapped["Order | None"] = relationship(back_populates="offer", cascade="all, delete-orphan")


class OfferItem(db.Model):
    """One requirement item in an offer. Name, quantity and unit are copied from the requirement."""

    __tablename__ = "offer_items"
    __table_args__ = (CheckConstraint("unit_price > 0"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    offer_id: Mapped[int] = mapped_column(ForeignKey("offers.id", ondelete="CASCADE"), index=True)
    requirement_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("requirement_items.id", ondelete="SET NULL")
    )
    item_name: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[float] = mapped_column(Numeric(14, 3))
    unit: Mapped[str] = mapped_column(String(20))
    unit_price: Mapped[float] = mapped_column(Numeric(14, 2))


class Order(db.Model):
    """An accepted offer. The seller moves it from confirmed to delivered to completed."""

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("status IN ('confirmed', 'delivered', 'completed')"),
        CheckConstraint("total > 0"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    offer_id: Mapped[int] = mapped_column(ForeignKey("offers.id", ondelete="CASCADE"), unique=True)
    total: Mapped[float] = mapped_column(Numeric(18, 2))
    status: Mapped[str] = mapped_column(String(20), default="confirmed")
    created_at: Mapped[datetime] = mapped_column(Timestamp, default=now)
    delivered_at: Mapped[datetime | None] = mapped_column(Timestamp)
    completed_at: Mapped[datetime | None] = mapped_column(Timestamp)

    offer: Mapped[Offer] = relationship(back_populates="order")

    @property
    def code(self):
        return f"ORD-{self.id:05d}"

    def to_json(self):
        return {
            "id": self.id,
            "code": self.code,
            "status": self.status,
            "total": plain_number(self.total),
            "createdAt": local_iso(self.created_at),
            "deliveredAt": self.delivered_at and local_iso(self.delivered_at),
            "completedAt": self.completed_at and local_iso(self.completed_at),
        }


class BudgetAdvice(db.Model):
    """The latest AI budget suggestion for a project, kept so it is not paid for twice."""

    __tablename__ = "budget_advice"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    estimation_id: Mapped[int | None] = mapped_column(ForeignKey("estimations.id", ondelete="SET NULL"))
    facts: Mapped[dict] = mapped_column(db.JSON)
    advice: Mapped[dict] = mapped_column(db.JSON)
    model: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(Timestamp, default=now)


# ---- Member-1: AI 3D design suggestion (3.7) ----


class DesignSuggestion(db.Model):
    """The latest AI 3D design suggestion for a project (feature 3.7). Only one is kept per project."""

    __tablename__ = "design_suggestions"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    brief: Mapped[dict] = mapped_column(db.JSON)
    # The AI's layout, as it came back (tidied).
    design: Mapped[dict] = mapped_column(db.JSON)
    # Walls, clear sizes, furniture and quantities, worked out by BuildWise from the layout.
    geometry: Mapped[dict] = mapped_column(db.JSON)
    checks: Mapped[list] = mapped_column(db.JSON)
    model: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(Timestamp, default=now)


# ---- Member-3: seller reviews and best sellers (3.6) ----


class SellerReview(db.Model):
    """A project manager's star rating of a seller. One per manager and seller; it can be changed."""

    __tablename__ = "seller_reviews"
    __table_args__ = (
        UniqueConstraint("seller_id", "reviewer_id"),
        CheckConstraint("rating BETWEEN 1 AND 5"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    seller_id: Mapped[int] = mapped_column(ForeignKey("sellers.id", ondelete="CASCADE"), index=True)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    rating: Mapped[int]
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp, default=now)
    updated_at: Mapped[datetime] = mapped_column(Timestamp, default=now)

    seller: Mapped[Seller] = relationship()
    reviewer: Mapped[User] = relationship()
