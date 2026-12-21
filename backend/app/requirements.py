"""Publishing and managing material requirements (Member-3, feature 1.3).

A project manager publishes a requirement with its own items, delivery area and needed-by date
(Member-2's offers page can also publish one straight from an estimation). Until a seller sends
an offer, the requirement can be edited or deleted. After that it can only be closed, so the
offers and orders stay as they were sent. Sellers see open requirements on their Requirements page.
"""
from flask import Blueprint, g, jsonify
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from . import ApiError
from .auth import require_role
from .models import Estimation, EstimationItem, Offer, Project, Requirement, RequirementItem, db, local_iso, now, plain_number
from .projects import get_open_project, get_project
from .validation import read_new_item, read_requirement

bp = Blueprint("requirements", __name__, url_prefix="/api")

LOCKED = "Sellers have already sent offers for this requirement. Close it and publish a new one instead."
LATEST_ESTIMATIONS = 3


def offer_counts(requirement_ids):
    """{requirement id: {status: count}} for offers that were not withdrawn."""
    counts = {}
    if not requirement_ids:
        return counts
    rows = db.session.execute(
        select(Offer.requirement_id, Offer.status, func.count())
        .where(Offer.requirement_id.in_(requirement_ids))
        .group_by(Offer.requirement_id, Offer.status)
    )
    for requirement_id, status, count in rows:
        counts.setdefault(requirement_id, {})[status] = count
    return counts


def has_offers(requirement):
    return db.session.scalar(select(func.count(Offer.id)).where(Offer.requirement_id == requirement.id)) > 0


def requirement_detail(requirement, counts, project=None):
    statuses = counts.get(requirement.id, {})
    sent = sum(n for status, n in statuses.items() if status != "withdrawn")
    any_offer = bool(statuses)
    item_json = [
        {
            "id": i.id,
            "name": i.item_name,
            "category": i.category,
            "quantity": plain_number(i.quantity),
            "unit": i.unit,
        }
        for i in requirement.items
    ]
    result = {
        "id": requirement.id,
        "title": requirement.title,
        "status": requirement.status,
        "area": requirement.site_area,
        "description": requirement.description,
        "neededBy": requirement.needed_by.isoformat() if requirement.needed_by else None,
        "publishedAt": local_iso(requirement.published_at),
        "closedAt": requirement.closed_at and local_iso(requirement.closed_at),
        "closureReason": requirement.closure_reason,
        "fromEstimation": requirement.estimation_id is not None,
        "items": item_json,
        "itemCount": len(item_json),
        "offers": {
            "total": sent,
            "waiting": statuses.get("pending", 0) + statuses.get("countered", 0),
            "accepted": statuses.get("accepted", 0),
        },
        "editable": requirement.status == "open" and not any_offer,
        "deletable": not any_offer,
    }
    if project is not None:
        result["project"] = {"id": project.code, "name": project.name, "status": project.status}
    return result


def get_requirement(project, requirement_id, lock=False):
    query = select(Requirement).where(Requirement.id == requirement_id, Requirement.project_id == project.id)
    if lock:
        query = query.with_for_update()
    requirement = db.session.scalar(query)
    if requirement is None:
        raise ApiError("Requirement not found.", 404)
    return requirement


def editable_requirement(code, requirement_id):
    project = get_open_project(code)
    requirement = get_requirement(project, requirement_id, lock=True)
    if requirement.status != "open":
        raise ApiError("This requirement is closed.", 409)
    if has_offers(requirement):
        raise ApiError(LOCKED, 409)
    return project, requirement


def reply(requirement, project=None, status=200):
    db.session.commit()
    requirement = db.session.scalar(
        select(Requirement).where(Requirement.id == requirement.id).options(selectinload(Requirement.items))
    )
    return jsonify(requirement_detail(requirement, offer_counts([requirement.id]), project)), status


def publish_with_items(project):
    """Publishes a requirement written by hand. Called by Member-2's publish endpoint when items are sent."""
    values = read_requirement()
    requirement = Requirement(
        project_id=project.id,
        title=values["title"],
        site_area=values["site_area"],
        description=values["description"],
        needed_by=values["needed_by"],
        site_lat=project.site_lat,
        site_lng=project.site_lng,
        status="open",
        published_at=now(),
    )
    requirement.items.extend(RequirementItem(**item) for item in values["items"])
    db.session.add(requirement)
    return reply(requirement, status=201)


@bp.get("/my-requirements")
@require_role("project_manager")
def my_requirements():
    """Every requirement across the manager's projects, open ones first, newest first."""
    rows = db.session.execute(
        select(Requirement, Project)
        .join(Project, Requirement.project_id == Project.id)
        .where(Project.owner_id == g.user.id)
        .options(selectinload(Requirement.items))
        .order_by(
            (Requirement.status == "open").desc(), Requirement.published_at.desc(), Requirement.id.desc()
        )
    ).all()
    counts = offer_counts([requirement.id for requirement, _ in rows])
    return jsonify([requirement_detail(requirement, counts, project) for requirement, project in rows])


@bp.get("/projects/<code>/requirements")
@require_role("project_manager")
def project_requirements(code):
    """The project's requirements, plus its latest estimations to start a new requirement from."""
    project = get_project(code)
    requirements = db.session.scalars(
        select(Requirement)
        .where(Requirement.project_id == project.id)
        .options(selectinload(Requirement.items))
        .order_by(Requirement.published_at.desc(), Requirement.id.desc())
    ).all()
    estimations = db.session.scalars(
        select(Estimation)
        .where(Estimation.project_id == project.id)
        .order_by(Estimation.created_at.desc(), Estimation.id.desc())
        .limit(LATEST_ESTIMATIONS)
    ).all()
    items = db.session.scalars(
        select(EstimationItem)
        .where(EstimationItem.estimation_id.in_([e.id for e in estimations]))
        .order_by(EstimationItem.id)
    ).all()
    counts = offer_counts([r.id for r in requirements])
    return jsonify(
        project={
            "id": project.code,
            "name": project.name,
            "area": project.area,
            "status": project.status,
            "open": project.status not in ("Completed", "Closed"),
        },
        requirements=[requirement_detail(r, counts) for r in requirements],
        estimations=[
            {
                "id": e.id,
                "title": e.title,
                "createdAt": local_iso(e.created_at),
                "items": [
                    {
                        "name": i.item_name,
                        "category": i.category,
                        "quantity": plain_number(i.quantity),
                        "unit": i.unit,
                    }
                    for i in items
                    if i.estimation_id == e.id
                ],
            }
            for e in estimations
        ],
    )


@bp.put("/projects/<code>/requirements/<int:requirement_id>")
@require_role("project_manager")
def update_requirement(code, requirement_id):
    values = read_requirement()
    project, requirement = editable_requirement(code, requirement_id)
    requirement.title = values["title"]
    requirement.site_area = values["site_area"]
    requirement.description = values["description"]
    requirement.needed_by = values["needed_by"]
    requirement.items.clear()
    db.session.flush()
    requirement.items.extend(RequirementItem(**item) for item in values["items"])
    return reply(requirement)


@bp.post("/projects/<code>/requirements/<int:requirement_id>/items")
@require_role("project_manager")
def add_item(code, requirement_id):
    values = read_new_item()
    _, requirement = editable_requirement(code, requirement_id)
    requirement.items.append(RequirementItem(**values))
    return reply(requirement, status=201)


@bp.delete("/projects/<code>/requirements/<int:requirement_id>/items/<int:item_id>")
@require_role("project_manager")
def remove_item(code, requirement_id, item_id):
    _, requirement = editable_requirement(code, requirement_id)
    item = next((i for i in requirement.items if i.id == item_id), None)
    if item is None:
        raise ApiError("Item not found.", 404)
    if len(requirement.items) == 1:
        raise ApiError("A requirement needs at least one item. Delete the requirement instead.", 409)
    requirement.items.remove(item)
    return reply(requirement)


@bp.delete("/projects/<code>/requirements/<int:requirement_id>")
@require_role("project_manager")
def delete_requirement(code, requirement_id):
    project = get_project(code)
    requirement = get_requirement(project, requirement_id, lock=True)
    if has_offers(requirement):
        raise ApiError("Sellers have sent offers for this requirement, so it is kept. Close it instead.", 409)
    db.session.delete(requirement)
    db.session.commit()
    return "", 204
