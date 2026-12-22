"""Claude-assisted budget suggestion for a project (feature 3.3).

BuildWise works out the facts (expected cost, budget comparison, the costliest items and
cheaper sellers) and Claude explains them. The latest suggestion is saved per project.
"""
from decimal import Decimal

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import delete, select

from . import ApiError, ai
from .auth import require_role
from .costs import cost_report
from .models import BudgetAdvice, db, local_iso, now, plain_number
from .projects import get_project

bp = Blueprint("advice", __name__, url_prefix="/api/projects/<code>/advice")
TOP_ITEMS = 5


def as_number(value):
    return plain_number(Decimal(str(value)))


def budget_facts(project, report):
    """The numbers the suggestion is about. Also shown on the page next to Claude's text."""
    items = report["items"]
    priced = [item for item in items if item["low"]]
    budget = Decimal(str(project.planned_budget))
    low, high = Decimal(str(report["low"])), Decimal(str(report["high"]))
    position = "within" if high <= budget else "over" if low > budget else "partly over"

    drivers = sorted(priced, key=lambda item: item["high"]["total"], reverse=True)[:TOP_ITEMS]
    savings = []
    for item in priced:
        saving = Decimal(str(item["high"]["total"])) - Decimal(str(item["low"]["total"]))
        if item["status"] == "matched" and saving > 0:
            savings.append((saving, item))
    savings.sort(key=lambda pair: pair[0], reverse=True)

    choice = lambda offer: {
        "product": offer["name"],
        "seller": offer["seller"],
        "unitPrice": offer["price"],
        "unit": offer["unit"],
        "total": offer["total"],
    }
    return {
        "project": {
            "name": project.name,
            "type": project.project_type,
            "location": f"{project.area}, {project.district}",
            "plannedBudget": plain_number(budget),
        },
        "estimation": {"title": next(e["title"] for e in report["estimations"] if e["id"] == report["estimationId"])},
        "expectedCost": {
            "low": as_number(low),
            "high": as_number(high),
            "pricedItems": len(priced),
            "unpricedItems": len(items) - len(priced),
            "shareOfBudgetAtLowest": round(float(low / budget * 100), 1),
            "shareOfBudgetAtHighest": round(float(high / budget * 100), 1),
        },
        "budget": {
            "planned": plain_number(budget),
            "position": position,
            "leftAtLowest": as_number(budget - low),
            "leftAtHighest": as_number(budget - high),
        },
        "items": [
            {
                "name": item["name"],
                "category": item["category"],
                "quantity": item["quantity"],
                "unit": item["unit"],
                "status": item["status"],
                "lowestOffer": choice(item["low"]) if item["low"] else None,
                "highestOffer": choice(item["high"]) if item["high"] else None,
            }
            for item in items
        ],
        "costDrivers": [
            {
                "item": item["name"],
                "quantity": item["quantity"],
                "unit": item["unit"],
                "low": item["low"]["total"],
                "high": item["high"]["total"],
                "shareOfHighest": round(float(Decimal(str(item["high"]["total"])) / high * 100), 1) if high else 0,
            }
            for item in drivers
        ],
        "savings": [
            {
                "item": item["name"],
                "cheapest": choice(item["low"]),
                "dearest": choice(item["high"]),
                "saving": as_number(saving),
                "sellerCount": item["productCount"],
            }
            for saving, item in savings[:TOP_ITEMS]
        ],
        "unpriced": [
            {
                "item": item["name"],
                "reason": "only sold in another unit" if item["status"] == "unit" else "no matching product",
            }
            for item in items
            if not item["low"]
        ],
    }


def advice_json(row):
    if row is None:
        return None
    return {
        "estimationId": row.estimation_id,
        "facts": row.facts,
        "advice": row.advice,
        "model": row.model,
        "createdAt": local_iso(row.created_at),
    }


@bp.get("")
@require_role("project_manager")
def latest(code):
    project = get_project(code)
    row = db.session.scalar(
        select(BudgetAdvice)
        .where(BudgetAdvice.project_id == project.id)
        .order_by(BudgetAdvice.created_at.desc(), BudgetAdvice.id.desc())
    )
    return jsonify(latest=advice_json(row))


@bp.post("")
@require_role("project_manager")
def generate(code):
    current_app.logger.warning("AI advice request received: project=%s", code)
    try:
        project = get_project(code)
        body = request.get_json(silent=True) or {}
        estimation_id = body.get("estimationId")
        if estimation_id is not None and (isinstance(estimation_id, bool) or not isinstance(estimation_id, int)):
            raise ApiError("Choose an estimation.", 400, {"estimationId": "Choose an estimation."})

        report = cost_report(project, estimation_id)
        if not report["estimations"]:
            raise ApiError("Import an estimation first. The suggestion is based on its expected cost.", 409)
        if report["flagged"] == len(report["items"]):
            raise ApiError(
                "None of the items has a marketplace price yet, so there is nothing to explain. "
                "Match the items on the Expected Cost page first.",
                409,
            )

        facts = budget_facts(project, report)
        advice, model = ai.write_advice(facts)
        # Only the latest suggestion is kept.
        db.session.execute(delete(BudgetAdvice).where(BudgetAdvice.project_id == project.id))
        row = BudgetAdvice(
            project_id=project.id,
            estimation_id=report["estimationId"],
            facts=facts,
            advice=advice,
            model=model,
            created_at=now(),
        )
        db.session.add(row)
        db.session.commit()
        current_app.logger.warning("AI advice final result: project=%s status=success model=%s", code, model)
        return jsonify(latest=advice_json(row)), 201
    except ApiError as error:
        current_app.logger.warning(
            "AI advice final result: project=%s status=error code=%s",
            code,
            error.status,
        )
        raise
    except Exception:
        current_app.logger.exception("AI advice final result: project=%s status=error", code)
        return jsonify(error="Something went wrong on the server.", fields={}), 500

