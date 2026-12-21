"""Marketplace listings (feature 2.2), seller profiles and open requirements.

Nearby search is feature 2.3 and publishing requirements is feature 1.3.
"""
from decimal import Decimal, InvalidOperation

from flask import Blueprint, g, jsonify, request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload, selectinload

from . import ApiError
from .auth import require_role
from .locations import distance_km, place
from .matching import same_spec, same_unit
from .models import Offer, Product, Project, Requirement, RequirementItem, Seller, User, db, local_iso, plain_number
from .validation import LIMIT, OPTIONS

bp = Blueprint("marketplace", __name__, url_prefix="/api")

SORTS = {
    "name": (Product.name, Product.price, Product.id),
    "price_asc": (Product.price, Product.name, Product.id),
    "price_desc": (Product.price.desc(), Product.name, Product.id),
}
MAX_QUERY = 100


def seller_json(seller):
    return {
        "id": seller.id,
        "name": seller.shop_name,
        "type": seller.seller_type,
        "area": seller.area,
        "address": seller.shop_address,
    }


def listing_json(product):
    return {
        "id": product.id,
        "name": product.name,
        "category": product.category,
        "brand": product.brand,
        "unit": product.unit,
        "price": plain_number(product.price),
        "stock": product.stock,
        "quantity": product.quantity,
        "updatedAt": local_iso(product.updated_at),
        "seller": seller_json(product.seller),
    }


def comparable(a, b):
    """The same product from another seller: same category, brand, unit and stated size or grade."""
    return (
        a.seller_id != b.seller_id
        and a.category == b.category
        and a.brand.strip().casefold() == b.brand.strip().casefold()
        and same_unit(a.unit, b.unit)
        and same_spec(a.name, b.name)
    )


def all_products(*conditions, order=SORTS["name"]):
    return db.session.scalars(
        select(Product).join(Product.seller).where(*conditions).options(joinedload(Product.seller)).order_by(*order)
    ).all()


def with_compare_counts(shown):
    """Listings, each with how many other sellers sell the same product."""
    if not shown:
        return []
    everything = all_products(Product.category.in_({p.category for p in shown}))
    return [listing_json(p) | {"compareCount": sum(comparable(p, other) for other in everything)} for p in shown]


def list_products(*conditions):
    return with_compare_counts(all_products(*conditions))


def read_filters():
    """Checks the query string. Unknown filter values are errors, not silently ignored."""
    args, errors, conditions = request.args, {}, []

    text = args.get("q", "").strip()
    if len(text) > MAX_QUERY:
        errors["q"] = f"Search must be {MAX_QUERY} characters or fewer."
    elif text:
        conditions.append(
            or_(
                *(
                    column.icontains(text, autoescape=True)
                    for column in (Product.name, Product.brand, Product.category, Seller.shop_name)
                )
            )
        )

    seller_type = args.get("sellerType", "")
    if seller_type:
        if seller_type not in OPTIONS["categories"]:
            errors["sellerType"] = "Unknown seller type."
        else:
            conditions.append(Seller.seller_type == seller_type)

    category = args.get("category", "")
    if category:
        if not any(category in names for names in OPTIONS["categories"].values()):
            errors["category"] = "Unknown category."
        else:
            conditions.append(Product.category == category)

    for name, column in (("brand", Product.brand), ("area", Seller.area)):
        value = args.get(name, "").strip()
        if len(value) > MAX_QUERY:
            errors[name] = "Too long."
        elif value:
            conditions.append(func.lower(column) == value.lower())

    prices = {}
    for name in ("minPrice", "maxPrice"):
        value = args.get(name, "").replace(",", "").strip()
        if not value:
            continue
        try:
            number = Decimal(value)
        except InvalidOperation:
            number = None
        if number is None or not number.is_finite() or not 0 <= number < LIMIT:
            errors[name] = "Enter a price of 0 or more."
        else:
            prices[name] = number
    if "minPrice" in prices and "maxPrice" in prices and prices["minPrice"] > prices["maxPrice"]:
        errors["maxPrice"] = "Maximum price must not be below the minimum."
    if "minPrice" in prices:
        conditions.append(Product.price >= prices["minPrice"])
    if "maxPrice" in prices:
        conditions.append(Product.price <= prices["maxPrice"])

    sort = args.get("sort", "name")
    if sort not in SORTS:
        errors["sort"] = "Unknown sort order."
    if errors:
        raise ApiError("Please fix the filters.", 400, errors)
    return conditions, SORTS[sort]


@bp.get("/marketplace")
@require_role()
def marketplace():
    """Listings matching the filters, each with how many other sellers sell the same product."""
    conditions, order = read_filters()
    return jsonify(with_compare_counts(all_products(*conditions, order=order)))


@bp.get("/marketplace/options")
@require_role()
def marketplace_options():
    """Values the filters can offer, taken from what is listed now."""
    rows = db.session.execute(select(Product.brand, Seller.area).join(Product.seller)).all()
    distinct = lambda values: sorted({v.strip() for v in values if v and v.strip()}, key=str.casefold)
    return jsonify(
        categories={kind: list(names) for kind, names in OPTIONS["categories"].items()},
        brands=distinct(brand for brand, _ in rows),
        areas=distinct(area for _, area in rows),
    )


@bp.get("/marketplace/<int:product_id>/compare")
@require_role()
def compare_prices(product_id):
    """The product and the same product from other sellers, cheapest first."""
    product = db.session.get(Product, product_id, options=[joinedload(Product.seller)])
    if product is None:
        raise ApiError("This product is no longer listed.", 404)
    others = [p for p in all_products(Product.category == product.category) if comparable(product, p)]
    rows = sorted([product, *others], key=lambda p: (p.stock == "Out of stock", p.price, p.id))
    in_stock = [p.price for p in rows if p.stock != "Out of stock"]
    return jsonify(
        product=listing_json(product),
        offers=[
            listing_json(p) | {"difference": plain_number(p.price - product.price)} for p in rows
        ],
        lowest=plain_number(min(in_stock)) if in_stock else None,
        highest=plain_number(max(in_stock)) if in_stock else None,
    )


@bp.get("/sellers/<int:seller_id>")
@require_role()
def seller_profile(seller_id):
    seller = db.session.get(Seller, seller_id)
    if seller is None:
        raise ApiError("Seller not found.", 404)
    # Phone and email stay private: contact goes through messages.
    return jsonify(seller_json(seller) | {"products": list_products(Product.seller_id == seller_id)})


@bp.get("/requirements")
@require_role("seller")
def open_requirements():
    """Open requirements, with only the items this kind of seller supplies, and the seller's latest offer."""
    kind = g.user.account_type
    rows = db.session.execute(
        select(Requirement, Project, User)
        .join(Project, Requirement.project_id == Project.id)
        .join(User, Project.owner_id == User.id)
        .where(Requirement.status == "open", Requirement.items.any(RequirementItem.category == kind))
        .options(selectinload(Requirement.items))
        .order_by(Requirement.published_at.desc(), Requirement.id.desc())
    ).all()
    latest = {}
    for offer in db.session.scalars(
        select(Offer)
        .where(Offer.seller_id == g.user.seller.id, Offer.requirement_id.in_([r.id for r, _, _ in rows]))
        .order_by(Offer.created_at, Offer.id)
    ):
        latest[offer.requirement_id] = {"id": offer.id, "status": offer.status}
    # Member-3 (1.3): how far each site is from the seller's shop, and when the materials are needed.
    shop = place(g.user.seller.latitude, g.user.seller.longitude, g.user.seller.area, g.user.seller.shop_address)

    def distance(requirement, project):
        site = place(requirement.site_lat, requirement.site_lng, requirement.site_area, project.area, project.address)
        if shop[0] is None or site[0] is None:
            return None
        return {"km": round(distance_km(shop[0], shop[1], site[0], site[1]), 1), "approximate": shop[2] or site[2]}

    return jsonify(
        [
            {
                "id": requirement.id,
                "title": requirement.title,
                "area": requirement.site_area,
                "description": requirement.description,
                "neededBy": requirement.needed_by.isoformat() if requirement.needed_by else None,
                "distance": distance(requirement, project),
                "publishedAt": local_iso(requirement.published_at),
                "project": project.name,
                "manager": owner.name,
                "items": [
                    {"id": i.id, "name": i.item_name, "quantity": plain_number(i.quantity), "unit": i.unit}
                    for i in requirement.items
                    if i.category == kind
                ],
                "myOffer": latest.get(requirement.id),
            }
            for requirement, project, owner in rows
        ]
    )
