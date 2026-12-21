"""Price offers against published requirements, and the orders they become (feature 3.4).

A seller sends an offer (pending). The project manager accepts it, rejects it, or counters
with another total (countered). The seller then accepts the counter, revises the offer
(pending again) or withdraws it. An accepted offer becomes an order whose status the seller
moves from confirmed to delivered to completed.
"""
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

from flask import Blueprint, g, jsonify, request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload

from . import ApiError
from .auth import require_role
from .costs import money, price_item, products_in_stock
from .models import (
    DHAKA,
    Estimation,
    EstimationItem,
    Offer,
    OfferItem,
    Order,
    Project,
    Requirement,
    RequirementItem,
    db,
    local_iso,
    now,
    plain_number,
)
from .projects import get_open_project, get_project
from .validation import read_counter, read_note, read_offer, read_order_status

bp = Blueprint("offers", __name__, url_prefix="/api")

OPEN = ("pending", "countered")
NEXT_STATUS = {"confirmed": "delivered", "delivered": "completed"}
MAX_TOTAL = Decimal(10) ** 15


def today():
    return datetime.now(DHAKA).date()


def expected_unit_prices(item, products):
    """Lowest and highest marketplace unit price for an item, in the item's own unit, or None."""
    priced = price_item(item, products)
    if not priced["low"]:
        return None
    return {"low": priced["low"]["price"], "high": priced["high"]["price"], "sellers": priced["productCount"]}


def as_item(row):
    """A requirement or offer item in the shape price_item expects."""
    return SimpleNamespace(
        id=row.id, item_name=row.item_name, category=row.category, quantity=row.quantity, unit=row.unit
    )


def offer_json(offer, products, show_project_code=False):
    items, low, high, offered, priced = [], Decimal(0), Decimal(0), Decimal(0), 0
    for item in offer.items:
        line_total = money(item.quantity * item.unit_price)
        expected = expected_unit_prices(as_item(item), products)
        if expected:
            priced += 1
            low += money(item.quantity * Decimal(str(expected["low"])))
            high += money(item.quantity * Decimal(str(expected["high"])))
            offered += line_total
        items.append(
            {
                "id": item.id,
                "requirementItemId": item.requirement_item_id,
                "name": item.item_name,
                "category": item.category,
                "quantity": plain_number(item.quantity),
                "unit": item.unit,
                "unitPrice": plain_number(item.unit_price),
                "total": plain_number(line_total),
                "expected": expected,
            }
        )
    requirement = offer.requirement
    project = requirement.project
    is_open = offer.status in OPEN
    return {
        "id": offer.id,
        "status": offer.status,
        "expired": is_open and offer.valid_until < today(),
        "total": plain_number(offer.total),
        "deliveryDays": offer.delivery_days,
        "validUntil": offer.valid_until.isoformat(),
        "note": offer.note,
        "counterTotal": plain_number(offer.counter_total),
        "counterNote": offer.counter_note,
        "decisionNote": offer.decision_note,
        "createdAt": local_iso(offer.created_at),
        "updatedAt": local_iso(offer.updated_at),
        "seller": {"id": offer.seller.id, "name": offer.seller.shop_name, "area": offer.seller.area},
        "requirement": {
            "id": requirement.id,
            "title": requirement.title,
            "status": requirement.status,
            "project": project.name,
            "projectId": project.code if show_project_code else None,
            "manager": project.owner.name,
        },
        "items": items,
        # Only the items with a marketplace price are compared, so like is set against like.
        "expected": {
            "low": plain_number(low),
            "high": plain_number(high),
            "offered": plain_number(offered),
            "pricedItems": priced,
            "unpricedItems": len(items) - priced,
        },
        "order": offer.order.to_json() if offer.order else None,
    }


def load_options():
    return (
        joinedload(Offer.seller),
        joinedload(Offer.requirement).joinedload(Requirement.project).joinedload(Project.owner),
        selectinload(Offer.items),
        joinedload(Offer.order),
    )


def reply(offer, status=200, show_project_code=False):
    db.session.commit()
    offer = db.session.scalar(select(Offer).where(Offer.id == offer.id).options(*load_options()))
    return jsonify(offer_json(offer, products_in_stock(), show_project_code)), status


def check_open(offer, *, valid=True):
    if offer.status not in OPEN:
        raise ApiError(f"This offer is already {offer.status}.", 409)
    if offer.requirement.status != "open":
        raise ApiError("This requirement is closed, so the offer can no longer change.", 409)
    if valid and offer.valid_until < today():
        raise ApiError("This offer has expired. The seller can send it again with a new date.", 409)


def touch(offer):
    offer.updated_at = now()


# ---- Seller ----


def open_requirement(requirement_id):
    """An open requirement that has items this seller supplies, with only those items."""
    requirement = db.session.scalar(
        select(Requirement).where(Requirement.id == requirement_id, Requirement.status == "open")
    )
    items = [i for i in requirement.items if i.category == g.user.account_type] if requirement else []
    if not items:
        raise ApiError("This requirement is not open for your products.", 404)
    return requirement, items


def my_offer(offer_id):
    offer = db.session.scalar(
        select(Offer)
        .where(Offer.id == offer_id, Offer.seller_id == g.user.seller.id)
        .with_for_update(of=Offer)
    )
    if offer is None:
        raise ApiError("Offer not found.", 404)
    return offer


def fill(offer, items, values):
    """Sets the offer's items and terms from checked form values."""
    by_id = {item.id: item for item in items}
    offer.items = [
        OfferItem(
            requirement_item_id=item_id,
            item_name=by_id[item_id].item_name,
            category=by_id[item_id].category,
            quantity=by_id[item_id].quantity,
            unit=by_id[item_id].unit,
            unit_price=price,
        )
        for item_id, price in values["prices"].items()
    ]
    total = sum((money(by_id[i].quantity * p) for i, p in values["prices"].items()), Decimal(0))
    if total >= MAX_TOTAL:
        raise ApiError("The total is too large.", 400, {"items": "The total is too large."})
    offer.total = total
    offer.delivery_days = values["delivery_days"]
    offer.valid_until = values["valid_until"]
    offer.note = values["note"]


@bp.get("/requirements/<int:requirement_id>/offer")
@require_role("seller")
def offer_form(requirement_id):
    """What a seller needs to write an offer: the items, their expected prices, and any open offer."""
    requirement, items = open_requirement(requirement_id)
    products = products_in_stock()
    current = db.session.scalar(
        select(Offer)
        .where(Offer.requirement_id == requirement.id, Offer.seller_id == g.user.seller.id, Offer.status.in_(OPEN))
        .options(*load_options())
    )
    project = db.session.get(Project, requirement.project_id)
    return jsonify(
        requirement={
            "id": requirement.id,
            "title": requirement.title,
            "area": requirement.site_area,
            "description": requirement.description,
            "publishedAt": local_iso(requirement.published_at),
            "project": project.name,
            "manager": project.owner.name,
            "items": [
                {
                    "id": item.id,
                    "name": item.item_name,
                    "quantity": plain_number(item.quantity),
                    "unit": item.unit,
                    "expected": expected_unit_prices(as_item(item), products),
                }
                for item in items
            ],
        },
        openOffer=offer_json(current, products) if current else None,
    )


@bp.post("/requirements/<int:requirement_id>/offers")
@require_role("seller")
def send_offer(requirement_id):
    requirement, items = open_requirement(requirement_id)
    values = read_offer({item.id for item in items})
    offer = Offer(requirement_id=requirement.id, seller_id=g.user.seller.id, status="pending")
    fill(offer, items, values)
    offer.created_at = offer.updated_at = now()
    db.session.add(offer)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        raise ApiError("You already have an open offer on this requirement. Revise it instead.", 409)
    return reply(offer, 201)


@bp.put("/offers/<int:offer_id>")
@require_role("seller")
def revise_offer(offer_id):
    offer = my_offer(offer_id)
    check_open(offer, valid=False)
    _, items = open_requirement(offer.requirement_id)
    values = read_offer({item.id for item in items})
    fill(offer, items, values)
    offer.status = "pending"
    offer.counter_total = offer.counter_note = None
    touch(offer)
    return reply(offer)


@bp.post("/offers/<int:offer_id>/withdraw")
@require_role("seller")
def withdraw_offer(offer_id):
    offer = my_offer(offer_id)
    if offer.status not in OPEN:
        raise ApiError(f"This offer is already {offer.status}.", 409)
    offer.status = "withdrawn"
    touch(offer)
    return reply(offer)


@bp.post("/offers/<int:offer_id>/accept-counter")
@require_role("seller")
def accept_counter(offer_id):
    offer = my_offer(offer_id)
    if offer.status != "countered":
        raise ApiError("There is no counter offer to accept.", 409)
    check_open(offer)
    offer.status = "accepted"
    offer.order = Order(total=offer.counter_total, status="confirmed", created_at=now())
    touch(offer)
    return reply(offer)


@bp.get("/offers")
@require_role("seller")
def list_my_offers():
    offers = db.session.scalars(
        select(Offer)
        .where(Offer.seller_id == g.user.seller.id)
        .options(*load_options())
        .order_by(Offer.updated_at.desc(), Offer.id.desc())
    ).all()
    products = products_in_stock()
    return jsonify([offer_json(offer, products) for offer in offers])


@bp.post("/orders/<int:order_id>/status")
@require_role("seller")
def update_order(order_id):
    status = read_order_status()
    order = db.session.scalar(
        select(Order)
        .join(Offer)
        .where(Order.id == order_id, Offer.seller_id == g.user.seller.id)
        .with_for_update(of=Order)
    )
    if order is None:
        raise ApiError("Order not found.", 404)
    if NEXT_STATUS.get(order.status) != status:
        raise ApiError(f"An order that is {order.status} cannot be marked {status}.", 409)
    order.status = status
    setattr(order, f"{status}_at", now())
    return reply(order.offer)


# ---- Project manager ----


def project_offer(project, offer_id):
    offer = db.session.scalar(
        select(Offer)
        .join(Requirement)
        .where(Offer.id == offer_id, Requirement.project_id == project.id)
        .with_for_update(of=Offer)
    )
    if offer is None:
        raise ApiError("Offer not found.", 404)
    return offer


@bp.get("/projects/<code>/offers")
@require_role("project_manager")
def project_offers(code):
    """The project's requirements, each with the offers sellers sent, newest first."""
    project = get_project(code)
    requirements = db.session.scalars(
        select(Requirement)
        .where(Requirement.project_id == project.id)
        .order_by(Requirement.published_at.desc(), Requirement.id.desc())
    ).all()
    offers = db.session.scalars(
        select(Offer)
        .where(Offer.requirement_id.in_([r.id for r in requirements]))
        .options(*load_options())
        .order_by(Offer.updated_at.desc(), Offer.id.desc())
    ).all()
    products = products_in_stock()
    return jsonify(
        requirements=[
            requirement_json(
                requirement,
                [
                    offer_json(offer, products, show_project_code=True)
                    for offer in offers
                    if offer.requirement_id == requirement.id and offer.status != "withdrawn"
                ],
            )
            for requirement in requirements
        ]
    )


def requirement_json(requirement, offers):
    return {
        "id": requirement.id,
        "title": requirement.title,
        "status": requirement.status,
        "publishedAt": local_iso(requirement.published_at),
        "itemCount": len(requirement.items),
        "offers": offers,
    }


@bp.post("/projects/<code>/requirements")
@require_role("project_manager")
def publish_requirement(code):
    project = get_open_project(code)
    body = request.get_json(silent=True) or {}
    if isinstance(body, dict) and "items" in body:
        # Member-3 (1.3): a requirement written by hand, with its own items, area and date.
        from .requirements import publish_with_items

        return publish_with_items(project)
    estimation_id = body.get("estimationId")
    if estimation_id is not None and (isinstance(estimation_id, bool) or not isinstance(estimation_id, int)):
        raise ApiError("Choose an estimation.", 400, {"estimationId": "Choose an estimation."})

    estimation = db.session.scalar(
        select(Estimation)
        .where(
            Estimation.project_id == project.id,
            Estimation.id == estimation_id if estimation_id is not None else True,
        )
        .order_by(Estimation.created_at.desc(), Estimation.id.desc())
    )
    if estimation is None:
        if estimation_id is not None:
            raise ApiError("Estimation not found.", 404)
        raise ApiError("Import an estimation first.", 409)

    items = db.session.scalars(
        select(EstimationItem)
        .where(EstimationItem.estimation_id == estimation.id)
        .order_by(EstimationItem.id)
    ).all()
    if not items:
        raise ApiError("The selected estimation has no items.", 409)

    duplicate = db.session.scalar(
        select(Requirement.id).where(
            Requirement.project_id == project.id,
            Requirement.estimation_id == estimation.id,
            Requirement.status == "open",
        )
    )
    if duplicate is not None:
        raise ApiError("This estimation has already been published as an open requirement.", 409)

    requirement = Requirement(
        project_id=project.id,
        estimation_id=estimation.id,
        title=f"{project.name} - {estimation.title}",
        site_area=project.area,
        site_lat=project.site_lat,
        site_lng=project.site_lng,
        status="open",
        published_at=now(),
    )
    requirement.items.extend(
        RequirementItem(
            item_name=item.item_name,
            category=item.category,
            quantity=item.quantity,
            unit=item.unit,
        )
        for item in items
    )
    db.session.add(requirement)
    db.session.commit()
    return jsonify(requirement_json(requirement, [])), 201


@bp.post("/projects/<code>/requirements/<int:requirement_id>/close")
@require_role("project_manager")
def close_requirement(code, requirement_id):
    project = get_project(code)
    requirement = db.session.get(Requirement, requirement_id)
    if requirement is None or requirement.project_id != project.id:
        raise ApiError("Requirement not found.", 404)
    if requirement.status == "closed":
        raise ApiError("This requirement is already closed.", 409)

    at = now()
    requirement.status = "closed"
    requirement.closure_reason = "Closed by project manager"
    requirement.closed_at = at
    db.session.commit()
    return jsonify(requirement_json(requirement, []))


@bp.post("/projects/<code>/offers/<int:offer_id>/accept")
@require_role("project_manager")
def accept_offer(code, offer_id):
    offer = project_offer(get_open_project(code), offer_id)
    if offer.status != "pending":
        check_open(offer)
        raise ApiError("This offer is waiting for the seller to answer your counter offer.", 409)
    check_open(offer)
    offer.status = "accepted"
    offer.order = Order(total=offer.total, status="confirmed", created_at=now())
    touch(offer)
    return reply(offer, show_project_code=True)


@bp.post("/projects/<code>/offers/<int:offer_id>/reject")
@require_role("project_manager")
def reject_offer(code, offer_id):
    note = read_note()
    offer = project_offer(get_open_project(code), offer_id)
    if offer.status not in OPEN:
        raise ApiError(f"This offer is already {offer.status}.", 409)
    offer.status = "rejected"
    offer.decision_note = note
    touch(offer)
    return reply(offer, show_project_code=True)


@bp.post("/projects/<code>/offers/<int:offer_id>/counter")
@require_role("project_manager")
def counter_offer(code, offer_id):
    total, note = read_counter()
    offer = project_offer(get_open_project(code), offer_id)
    if offer.status != "pending":
        check_open(offer)
        raise ApiError("You already sent a counter offer. Wait for the seller to answer.", 409)
    check_open(offer)
    if total >= offer.total:
        message = "A counter offer must be lower than the seller's total."
        raise ApiError(message, 400, {"total": message})
    offer.status = "countered"
    offer.counter_total = total
    offer.counter_note = note
    touch(offer)
    return reply(offer, show_project_code=True)
