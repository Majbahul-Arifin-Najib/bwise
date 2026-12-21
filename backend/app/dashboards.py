"""Activity dashboards for project managers and sellers (Member-3, feature 3.5).

A manager sees their projects' budgets against the expected material cost and the offers and
orders they received. A seller sees the open requirements they can supply, the offers they
sent, their sales by month and where they stand among sellers of their kind.
"""
from datetime import datetime

from flask import Blueprint, g, jsonify
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from .auth import require_role
from .costs import cost_report
from .models import DHAKA, Offer, Project, Requirement, RequirementItem, db, local_iso, plain_number
from .reviews import best_sellers_json, rankings, standing

bp = Blueprint("dashboards", __name__, url_prefix="/api")

RECENT = 6
MONTHS = 6
TOP_SELLERS = 3
SOLD = ("confirmed", "delivered", "completed")


def offer_row(offer):
    requirement = offer.requirement
    return {
        "id": offer.id,
        "status": offer.status,
        "total": plain_number(offer.counter_total if offer.status == "countered" else offer.total),
        "updatedAt": local_iso(offer.updated_at),
        "seller": {"id": offer.seller.id, "name": offer.seller.shop_name},
        "requirement": requirement.title,
        "project": {"id": requirement.project.code, "name": requirement.project.name},
        "order": offer.order and {"code": offer.order.code, "status": offer.order.status},
    }


def offers_with(*conditions):
    return db.session.scalars(
        select(Offer)
        .join(Requirement, Offer.requirement_id == Requirement.id)
        .join(Project, Requirement.project_id == Project.id)
        .where(Offer.status != "withdrawn", *conditions)
        .options(
            joinedload(Offer.seller),
            joinedload(Offer.order),
            joinedload(Offer.requirement).joinedload(Requirement.project),
        )
        .order_by(Offer.updated_at.desc(), Offer.id.desc())
    ).unique().all()


def status_counts(offers):
    counts = {status: 0 for status in ("pending", "countered", "accepted", "rejected")}
    for offer in offers:
        counts[offer.status] = counts.get(offer.status, 0) + 1
    return counts


def last_months(count, today=None):
    today = today or datetime.now(DHAKA).date()
    year, month = today.year, today.month
    keys = []
    for _ in range(count):
        keys.append(f"{year:04d}-{month:02d}")
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return keys[::-1]


def top_sellers(ranked):
    return best_sellers_json(ranked, top=TOP_SELLERS)


def manager_dashboard():
    projects = db.session.scalars(
        select(Project).where(Project.owner_id == g.user.id).order_by(Project.created_at.desc(), Project.id.desc())
    ).all()
    requirements = db.session.scalars(
        select(Requirement).join(Project).where(Project.owner_id == g.user.id)
    ).all()
    offers = offers_with(Project.owner_id == g.user.id)
    orders = [o.order for o in offers if o.order]

    rows = []
    for project in projects:
        report = cost_report(project)
        mine = [o for o in offers if o.requirement.project_id == project.id]
        rows.append(
            {
                "id": project.code,
                "name": project.name,
                "status": project.status,
                "plannedBudget": plain_number(project.planned_budget),
                "expectedLow": report["low"],
                "expectedHigh": report["high"],
                "ordered": plain_number(sum(o.order.total for o in mine if o.order)),
                "offers": len(mine),
                "openRequirements": sum(1 for r in requirements if r.project_id == project.id and r.status == "open"),
            }
        )

    return {
        "role": "project_manager",
        "summary": {
            "projects": len(projects),
            "activeProjects": sum(1 for p in projects if p.status not in ("Completed", "Closed")),
            "plannedBudget": plain_number(sum(p.planned_budget for p in projects)),
            "expectedLow": plain_number(sum(r["expectedLow"] for r in rows)),
            "expectedHigh": plain_number(sum(r["expectedHigh"] for r in rows)),
            "openRequirements": sum(1 for r in requirements if r.status == "open"),
            "closedRequirements": sum(1 for r in requirements if r.status == "closed"),
            "offers": len(offers),
            "offerStatus": status_counts(offers),
            "orders": len(orders),
            "ordered": plain_number(sum(o.total for o in orders)),
            "completedOrders": sum(1 for o in orders if o.status == "completed"),
        },
        "projects": rows,
        "recentOffers": [offer_row(o) for o in offers[:RECENT]],
        "bestSellers": top_sellers(rankings()),
    }


def seller_dashboard():
    seller = g.user.seller
    kind = seller.seller_type
    open_requirements = db.session.scalars(
        select(Requirement)
        .where(Requirement.status == "open", Requirement.items.any(RequirementItem.category == kind))
        .order_by(Requirement.published_at.desc(), Requirement.id.desc())
    ).all()
    offers = offers_with(Offer.seller_id == seller.id)
    latest = {}
    for offer in reversed(offers):  # oldest first, so the newest wins
        latest[offer.requirement_id] = offer.status
    orders = [o.order for o in offers if o.order and o.order.status in SOLD]

    months = last_months(MONTHS)
    sales = dict.fromkeys(months, 0)
    for order in orders:
        key = local_iso(order.created_at)[:7]
        if key in sales:
            sales[key] += order.total

    ranked = rankings()
    me = standing(seller.id, ranked)
    return {
        "role": "seller",
        "summary": {
            "openRequirements": len(open_requirements),
            "offers": len(offers),
            "offerStatus": status_counts(offers),
            "waitingOffers": sum(1 for o in offers if o.status in ("pending", "countered")),
            "orders": len(orders),
            "sales": plain_number(sum(o.total for o in orders)),
            "completedOrders": sum(1 for o in orders if o.status == "completed"),
            "rating": me["average"] if me else None,
            "reviewCount": me["reviewCount"] if me else 0,
            "rank": me["rank"] if me else None,
            "outOf": me["outOf"] if me else None,
            "isBestSeller": bool(me and me["isBestSeller"]),
        },
        "matchingRequirements": [
            {
                "id": r.id,
                "title": r.title,
                "area": r.site_area,
                "neededBy": r.needed_by.isoformat() if r.needed_by else None,
                "publishedAt": local_iso(r.published_at),
                "itemCount": sum(1 for i in r.items if i.category == kind),
                "myOffer": latest.get(r.id),
            }
            for r in open_requirements[:RECENT]
        ],
        "recentOffers": [offer_row(o) for o in offers[:RECENT]],
        "monthlySales": [{"month": key, "sales": plain_number(sales[key])} for key in months],
        "bestSellers": top_sellers(ranked),
    }


@bp.get("/dashboard")
@require_role()
def dashboard():
    return jsonify(seller_dashboard() if g.user.is_seller else manager_dashboard())
