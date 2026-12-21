"""Nearby sellers (Member-3, feature 2.3).

Finds sellers within a distance of a point: one of the manager's project sites, a seller's own
shop, or the centre of an area. Distances are straight-line (haversine) kilometres. A shop or
site without exact coordinates is placed at the centre of its area and marked as approximate.
"""
from flask import Blueprint, g, jsonify, request
from sqlalchemy import func, select

from . import ApiError
from .auth import require_role
from .locations import AREAS, LATITUDE_RANGE, LONGITUDE_RANGE, distance_km, place
from .models import Product, Project, Seller, db
from .reviews import rankings, rating_stats
from .validation import read_location

bp = Blueprint("nearby", __name__, url_prefix="/api")

RADIUS_DEFAULT, RADIUS_MAX = 5, 50
TYPES = ("all", "raw_material", "sanitaryware")


def shop_place(seller):
    latitude, longitude, approximate = place(seller.latitude, seller.longitude, seller.area, seller.shop_address)
    return {"lat": latitude, "lng": longitude, "approximate": approximate}


def project_place(project):
    latitude, longitude, approximate = place(
        project.site_lat, project.site_lng, project.area, project.address, project.district
    )
    return {"lat": latitude, "lng": longitude, "approximate": approximate}


@bp.get("/nearby/origins")
@require_role()
def origins():
    """Places a search can start from: the manager's projects or the seller's shop, and known areas."""
    result = {"projects": [], "shop": None, "areas": [{"name": n, "lat": la, "lng": ln} for n, (la, ln) in AREAS.items()]}
    if g.user.is_seller:
        result["shop"] = {"name": g.user.seller.shop_name, "area": g.user.seller.area} | shop_place(g.user.seller)
    else:
        projects = db.session.scalars(
            select(Project).where(Project.owner_id == g.user.id).order_by(Project.created_at.desc(), Project.id.desc())
        )
        for project in projects:
            point = project_place(project)
            if point["lat"] is not None:
                result["projects"].append({"id": project.code, "name": project.name, "area": project.area} | point)
    return jsonify(result)


def read_search():
    args, errors = request.args, {}

    def number(name, low, high, message, default=None):
        text = args.get(name)
        if text is None and default is not None:
            return default
        try:
            value = float(text)
        except (TypeError, ValueError):
            value = None
        if value is None or not low <= value <= high:
            errors[name] = message
        return value

    latitude = number("lat", *LATITUDE_RANGE, "Choose a place in Bangladesh to search from.")
    longitude = number("lng", *LONGITUDE_RANGE, "Choose a place in Bangladesh to search from.")
    radius = number("radius", 0.5, RADIUS_MAX, f"Choose a distance from 0.5 to {RADIUS_MAX} km.", RADIUS_DEFAULT)
    kind = args.get("type", "all")
    if kind not in TYPES:
        errors["type"] = "Choose a seller type."
    if errors:
        raise ApiError(next(iter(errors.values())), 400, errors)
    return latitude, longitude, radius, kind


@bp.get("/nearby")
@require_role()
def nearby_sellers():
    """Sellers within `radius` km of (lat, lng), nearest first."""
    latitude, longitude, radius, kind = read_search()
    query = select(Seller)
    if kind != "all":
        query = query.where(Seller.seller_type == kind)
    stats = rating_stats()
    ranked = rankings()
    best = {rows[0]["id"] for rows in ranked.values() if rows and rows[0]["isBestSeller"]}
    products = dict(db.session.execute(select(Product.seller_id, func.count(Product.id)).group_by(Product.seller_id)).all())
    own = g.user.seller.id if g.user.is_seller else None

    found, unplaced = [], 0
    for seller in db.session.scalars(query):
        point = shop_place(seller)
        if point["lat"] is None:
            unplaced += 1
            continue
        distance = distance_km(latitude, longitude, point["lat"], point["lng"])
        if distance > radius:
            continue
        average, count = stats.get(seller.id, (None, 0))
        found.append(
            {
                "id": seller.id,
                "name": seller.shop_name,
                "type": seller.seller_type,
                "area": seller.area,
                "address": seller.shop_address,
                **point,
                "distanceKm": round(distance, 2),
                "rating": average,
                "reviewCount": count,
                "isBestSeller": seller.id in best,
                "productCount": products.get(seller.id, 0),
                "isYou": seller.id == own,
            }
        )
    found.sort(key=lambda s: (s["distanceKm"], s["name"].casefold()))
    return jsonify(
        origin={"lat": latitude, "lng": longitude}, radius=radius, type=kind, sellers=found, withoutLocation=unplaced
    )


@bp.put("/seller/location")
@require_role("seller")
def set_shop_location():
    """A seller pins their shop's exact location, so distances to it are exact."""
    latitude, longitude = read_location()
    seller = g.user.seller
    seller.latitude, seller.longitude = latitude, longitude
    db.session.commit()
    return jsonify({"name": seller.shop_name, "area": seller.area} | shop_place(seller))
