"""Expected material cost of a project (feature 3.1)."""
from decimal import ROUND_HALF_UP, Decimal

from flask import Blueprint, g, jsonify, request
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from . import ApiError
from .auth import require_role
from .matching import kind_of, same_spec, same_unit
from .models import Estimation, EstimationItem, ItemMatch, Product, Seller, db, local_iso, plain_number
from .projects import get_open_project, get_project
from .validation import read_match

bp = Blueprint("costs", __name__, url_prefix="/api/projects/<code>/cost")


def money(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def offer(item, product, factor=Decimal(1)):
    """What buying the whole quantity of an item as this product would cost."""
    return {
        "productId": product.id,
        "name": product.name,
        "seller": product.seller.shop_name,
        "price": plain_number(product.price),
        "unit": product.unit,
        "total": money(item.quantity * factor * product.price),
        "stock": product.stock,
    }


def price_item(item, products):
    """The item with its status and its cheapest and dearest offers.

    status: matched | manual | unit (only other units are sold) | none
    Works for requirement items too, which have no manual match.
    """
    match = getattr(item, "match", None)
    result = {
        "id": item.id,
        "name": item.item_name,
        "category": item.category,
        "quantity": plain_number(item.quantity),
        "unit": item.unit,
        "factor": None,
        "productCount": 0,
        "low": None,
        "high": None,
    }
    if match and match.product:
        chosen = offer(item, match.product, match.factor)
        return result | {
            "status": "manual",
            "factor": plain_number(match.factor),
            "productCount": 1,
            "low": chosen,
            "high": chosen,
        }

    kind = kind_of(item.item_name, item.category)
    similar = [
        product
        for product in products
        if product.seller.seller_type == item.category
        and product.category == kind
        and same_spec(item.item_name, product.name)
    ]
    usable = sorted((p for p in similar if same_unit(item.unit, p.unit)), key=lambda p: (p.price, p.id))
    if not usable:
        return result | {"status": "unit" if similar else "none"}
    return result | {
        "status": "matched",
        "productCount": len(usable),
        "low": offer(item, usable[0]),
        "high": offer(item, usable[-1]),
    }


def products_in_stock():
    return db.session.scalars(
        select(Product).where(Product.stock != "Out of stock").options(joinedload(Product.seller))
    ).all()


def cost_report(project, estimation_id=None):
    estimations = db.session.scalars(
        select(Estimation)
        .where(Estimation.project_id == project.id)
        .order_by(Estimation.created_at.desc(), Estimation.id.desc())
    ).all()
    report = {
        "estimations": [
            {"id": e.id, "title": e.title, "createdAt": local_iso(e.created_at)} for e in estimations
        ],
        "estimationId": None,
        "items": [],
        "low": 0,
        "high": 0,
        "flagged": 0,
    }
    if not estimations:
        return report
    chosen = estimations[0]
    if estimation_id is not None:
        chosen = next((e for e in estimations if e.id == estimation_id), None)
        if chosen is None:
            raise ApiError("Estimation not found.", 404)

    items = db.session.scalars(
        select(EstimationItem)
        .where(EstimationItem.estimation_id == chosen.id)
        .options(joinedload(EstimationItem.match).joinedload(ItemMatch.product).joinedload(Product.seller))
        .order_by(EstimationItem.id)
    ).all()
    products = products_in_stock()
    rows = [price_item(item, products) for item in items]
    priced = [row for row in rows if row["low"]]
    report |= {
        "estimationId": chosen.id,
        "items": rows,
        "low": plain_number(sum(row["low"]["total"] for row in priced)),
        "high": plain_number(sum(row["high"]["total"] for row in priced)),
        "flagged": len(rows) - len(priced),
    }
    for row in priced:
        for side in ("low", "high"):
            row[side] = row[side] | {"total": plain_number(row[side]["total"])}
    return report


def get_item(project, item_id):
    item = db.session.scalar(
        select(EstimationItem)
        .join(Estimation)
        .where(EstimationItem.id == item_id, Estimation.project_id == project.id)
    )
    if item is None:
        raise ApiError("Estimation item not found.", 404)
    return item


@bp.get("")
@require_role("project_manager")
def get_cost(code):
    return jsonify(cost_report(get_project(code), request.args.get("estimation", type=int)))


@bp.put("/items/<int:item_id>/match")
@require_role("project_manager")
def set_match(code, item_id):
    product_id, factor = read_match()
    project = get_open_project(code)
    item = get_item(project, item_id)
    product = db.session.get(Product, product_id, options=[joinedload(Product.seller)])
    if product is None or product.seller.seller_type != item.category:
        raise ApiError("Choose a product from the list.", 400, {"product": "Choose a product."})
    if same_unit(item.unit, product.unit):
        factor = Decimal(1)
    elif factor is None:
        message = f"Enter how many {product.unit.lower()} make 1 {item.unit}."
        raise ApiError(message, 400, {"factor": message})

    if item.match:
        item.match.product_id, item.match.factor = product.id, factor
    else:
        item.match = ItemMatch(product_id=product.id, factor=factor)
    db.session.commit()
    return jsonify(cost_report(project, item.estimation_id))


@bp.delete("/items/<int:item_id>/match")
@require_role("project_manager")
def clear_match(code, item_id):
    project = get_open_project(code)
    item = get_item(project, item_id)
    item.match = None
    db.session.commit()
    return jsonify(cost_report(project, item.estimation_id))
