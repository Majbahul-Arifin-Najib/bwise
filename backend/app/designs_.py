"""AI 3D design suggestion for a project (feature 3.7).

The project manager fills in a brief. Claude suggests a layout, BuildWise checks it and sends the
hard problems back to Claude to fix (at most twice), then works out the walls, sizes, furniture,
checks and quantities itself. Only the latest suggestion per project is kept.
"""
import io
import math
import re
import time

from flask import Blueprint, jsonify, request, send_file
from sqlalchemy import delete, select

from . import ApiError, design_ai_, design_geometry_
from .auth import require_role
from .design_dxf_ import plan_dxf
from .models import DesignSuggestion, db, local_iso, now
from .projects import get_project
from .validation import read_design_brief

bp = Blueprint("designs", __name__, url_prefix="/api/projects/<code>/design")
MAX_FIXES = 2
# Generous limits on what the AI sends back, so a runaway answer cannot slow the server down.
MAX_FLOORS, MAX_ROOMS, MAX_OPENINGS, MAX_WHY = 8, 80, 200, 6
LIMIT_FT = 200.0  # plots are at most 100 ft, so anything past 200 ft is nonsense


def _number(value):
    """Rounded to 0.01 ft and kept within 200 ft, so a wild value cannot make the geometry slow."""
    value = float(value)
    return round(min(max(value, -LIMIT_FT), LIMIT_FT), 2) if math.isfinite(value) else 0.0


def _text(value, limit):
    # One line: names end up in the DXF file, where a line break would break the format.
    return " ".join(str(value).split())[:limit]


def tidy(design):
    """The AI's design with lengths capped, numbers rounded to 0.01 ft and text trimmed."""
    number = _number
    floors = []
    for floor in design.get("floors", [])[:MAX_FLOORS]:
        floors.append({
            "name": _text(floor.get("name", ""), 40) or f"Floor {len(floors)}",
            "rooms": [
                {"name": _text(room["name"], 40) or room["use"], "use": room["use"],
                 **{key: number(room[key]) for key in ("x", "y", "width", "length")}}
                for room in floor.get("rooms", [])[:MAX_ROOMS]
            ],
            "openings": [
                {"kind": opening["kind"], "orientation": opening["orientation"],
                 **{key: number(opening[key]) for key in ("at", "start", "end")}}
                for opening in floor.get("openings", [])[:MAX_OPENINGS]
            ],
        })
    return {"floors": floors, "why": [_text(reason, 300) for reason in design.get("why", [])[:MAX_WHY]]}


def suggestion_json(row):
    if row is None:
        return None
    return {
        "brief": row.brief,
        "why": row.design.get("why", []),
        "geometry": row.geometry,
        "checks": row.checks,
        "model": row.model,
        "createdAt": local_iso(row.created_at),
    }


def latest_row(project):
    return db.session.scalar(
        select(DesignSuggestion)
        .where(DesignSuggestion.project_id == project.id)
        .order_by(DesignSuggestion.created_at.desc(), DesignSuggestion.id.desc())
    )


@bp.get("")
@require_role("project_manager")
def latest(code):
    return jsonify(latest=suggestion_json(latest_row(get_project(code))))


@bp.post("")
@require_role("project_manager")
def suggest(code):
    project = get_project(code)
    brief = read_design_brief()
    width, depth = brief["width"], brief["depth"]

    # Every AI call for this suggestion shares one time limit, so the request ends before the host stops it.
    deadline = time.monotonic() + design_ai_.TIME_BUDGET_SECONDS
    design, model = design_ai_.suggest_design(brief, deadline=deadline)
    design = tidy(design)
    problems = design_geometry_.errors(design, width, depth)
    tries, stopped = 1, False
    while problems and tries <= MAX_FIXES:
        try:
            fixed, model = design_ai_.suggest_design(brief, problems=problems, previous=design, deadline=deadline)
        except design_ai_.AiUnavailable:
            # Keep the design we have; the checks show what is still wrong.
            stopped = True
            break
        tries += 1
        design = tidy(fixed)
        problems = design_geometry_.errors(design, width, depth)

    checks = design_geometry_.check(design, brief, width, depth)
    if problems:
        reason = "the AI service stopped answering" if stopped else f"{tries} tries"
        checks.insert(0, {
            "state": "no",
            "title": "The AI could not fix every problem",
            "detail": f"{len(problems)} problem{'s are' if len(problems) > 1 else ' is'} left after {reason}. "
                      "They are marked below. Suggest again, or change the brief.",
        })
    # Only the latest suggestion is kept.
    db.session.execute(delete(DesignSuggestion).where(DesignSuggestion.project_id == project.id))
    row = DesignSuggestion(
        project_id=project.id,
        brief=brief,
        design=design,
        geometry=design_geometry_.build(design, brief),
        checks=checks,
        model=model,
        created_at=now(),
    )
    db.session.add(row)
    db.session.commit()
    return jsonify(latest=suggestion_json(row)), 201


@bp.get("/dxf")
@require_role("project_manager")
def download_dxf(code):
    project = get_project(code)
    row = latest_row(project)
    if row is None:
        raise ApiError("There is no design to download yet.", 404)
    floors = row.geometry["floors"]
    floor = request.args.get("floor", "1")
    if not floor.isdigit() or not 1 <= int(floor) <= len(floors):
        raise ApiError(f"Choose a floor from 1 to {len(floors)}.", 400)
    index = int(floor) - 1
    data = plan_dxf(row.geometry, index, project.name, project.code)
    slug = re.sub(r"[^a-z0-9]+", "-", floors[index]["name"].lower()).strip("-") or f"floor-{floor}"
    return send_file(
        io.BytesIO(data),
        mimetype="application/dxf",
        as_attachment=True,
        download_name=f"{project.code}-{slug}-plan.dxf",
    )
