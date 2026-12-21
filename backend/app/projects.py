from flask import Blueprint, g, jsonify
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from . import ApiError
from .auth import require_role
from .codes import next_code
from .models import Project, Requirement, User, db, now
from .validation import read_closing, read_project

bp = Blueprint("projects", __name__, url_prefix="/api/projects")


def format_bdt(amount):
    """South Asian digit grouping, matching the screens: 8500000 becomes 'BDT 85,00,000'."""
    whole, _, decimals = f"{amount:.2f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    decimals = decimals.rstrip("0")
    return "BDT " + ",".join(groups + [tail]) + (f".{decimals}" if decimals else "")


def format_date(value):
    return value.strftime("%d %b %Y")


def add_project(owner, values, at=None, **extra):
    """Adds a project with its first history entry. The caller commits."""
    at = at or now()
    db.session.execute(select(User.id).where(User.id == owner.id).with_for_update())
    project = Project(
        owner_id=owner.id,
        code=next_code(f"PRJ-{at.year}-", Project.code, Project.owner_id == owner.id),
        created_at=at,
        updated_at=at,
        budget_updated_at=at,
        **values,
        **extra,
    )
    project.log("created", "Project created", at)
    db.session.add(project)
    db.session.flush()
    return project


def get_project(code, lock=False):
    query = select(Project).where(Project.owner_id == g.user.id, Project.code == code)
    project = db.session.scalar(query.with_for_update() if lock else query)
    if project is None:
        raise ApiError("Project not found.", 404)
    return project


def get_open_project(code):
    project = get_project(code, lock=True)
    if project.status == "Closed":
        raise ApiError("This project is closed and can no longer be edited.", 409)
    return project


def saved(project, status=200):
    db.session.commit()
    return jsonify(project.to_json()), status


@bp.get("")
@require_role("project_manager")
def list_projects():
    projects = db.session.scalars(
        select(Project)
        .where(Project.owner_id == g.user.id)
        .options(selectinload(Project.activity))
        .order_by(Project.created_at.desc(), Project.id.desc())
    )
    return jsonify([project.to_json() for project in projects])


@bp.post("")
@require_role("project_manager")
def create_project():
    return saved(add_project(g.user, read_project()), 201)


@bp.put("/<code>")
@require_role("project_manager")
def update_project(code):
    values = read_project()
    project = get_open_project(code)
    changed = {key for key, value in values.items() if getattr(project, key) != value}
    if not changed:
        return saved(project)

    at = now()
    if changed & {"name", "project_type", "division", "district", "area", "address"}:
        project.log("edit", "Project details updated", at)
    if "end_date" in changed:
        project.log("edit", f"Expected end date changed to {format_date(values['end_date'])}", at)
    if "start_date" in changed:
        project.log("edit", f"Expected start date changed to {format_date(values['start_date'])}", at)
    if "planned_budget" in changed:
        project.log("edit", f"Planned budget updated to {format_bdt(values['planned_budget'])}", at)
        project.budget_updated_at = at
    if "status" in changed:
        project.log("status", f"Status changed from {project.status} to {values['status']}", at)
    if changed & {"division", "district", "area", "address"}:
        # The stored coordinates belonged to the old location.
        project.site_lat = project.site_lng = None

    for key, value in values.items():
        setattr(project, key, value)
    project.updated_at = at
    db.session.flush()
    db.session.refresh(project)
    return saved(project)


@bp.post("/<code>/close")
@require_role("project_manager")
def close_project(code):
    reason, note = read_closing()
    project = get_open_project(code)
    at = now()
    project.status = "Closed"
    project.close_reason = reason
    project.close_note = note or None
    project.updated_at = at
    db.session.execute(
        update(Requirement)
        .where(Requirement.project_id == project.id, Requirement.status == "open")
        .values(status="closed", closure_reason="Project closed", closed_at=at)
    )
    project.log("closed", f"Project closed: {reason}" + (f" ({note})" if note else ""), at)
    db.session.flush()
    db.session.refresh(project)
    return saved(project)
