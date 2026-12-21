"""Seller reviews and best sellers (Member-3, feature 3.6).

Project managers give sellers 1 to 5 stars, with an optional comment. Each manager has one
review per seller, which they can change or remove. Sellers of each kind (raw material and
sanitaryware) are ranked by their average stars, then by how many reviews they have, then by
how many orders they completed. The top seller of each kind with at least one review is that
kind's best seller.
"""
from flask import Blueprint, g, jsonify
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from . import ApiError
from .auth import require_role
from .models import Offer, Order, Seller, SellerReview, User, db, local_iso, now, plain_number
from .validation import OPTIONS, read_review

bp = Blueprint("reviews", __name__, url_prefix="/api")

TOP = 10


def rating_stats():
    """{seller id: (average stars rounded to 0.1, review count)}."""
    rows = db.session.execute(
        select(SellerReview.seller_id, func.avg(SellerReview.rating), func.count(SellerReview.id)).group_by(
            SellerReview.seller_id
        )
    )
    return {seller_id: (round(float(average), 1), count) for seller_id, average, count in rows}


def completed_orders():
    """{seller id: (completed orders, their total value)}."""
    rows = db.session.execute(
        select(Offer.seller_id, func.count(Order.id), func.coalesce(func.sum(Order.total), 0))
        .join(Order, Order.offer_id == Offer.id)
        .where(Order.status == "completed")
        .group_by(Offer.seller_id)
    )
    return {seller_id: (count, total) for seller_id, count, total in rows}


def rankings():
    """{seller type: [ranked rows, best first]}."""
    stats, orders = rating_stats(), completed_orders()
    ranked = {kind: [] for kind in OPTIONS["itemCategories"]}
    for seller in db.session.scalars(select(Seller)):
        average, count = stats.get(seller.id, (None, 0))
        done, sales = orders.get(seller.id, (0, 0))
        ranked[seller.seller_type].append(
            {
                "id": seller.id,
                "name": seller.shop_name,
                "area": seller.area,
                "type": seller.seller_type,
                "average": average,
                "reviewCount": count,
                "completedOrders": done,
                "sales": plain_number(sales),
            }
        )
    for rows in ranked.values():
        rows.sort(key=lambda r: (-(r["average"] or 0), -r["reviewCount"], -r["completedOrders"], r["name"].casefold()))
        for rank, row in enumerate(rows, start=1):
            row["rank"] = rank
            row["isBestSeller"] = rank == 1 and row["reviewCount"] > 0
    return ranked


def best_seller_ids(ranked=None):
    ranked = ranked or rankings()
    return {rows[0]["id"] for rows in ranked.values() if rows and rows[0]["isBestSeller"]}


def standing(seller_id, ranked=None):
    """The seller's row in its ranking, with how many sellers of its kind there are."""
    ranked = ranked or rankings()
    for rows in ranked.values():
        for row in rows:
            if row["id"] == seller_id:
                return row | {"outOf": len(rows)}
    return None


def best_sellers_json(ranked, top=TOP):
    return [
        {"type": kind, "label": label, "sellers": ranked[kind][:top]}
        for kind, label in OPTIONS["itemCategories"].items()
    ]


@bp.get("/best-sellers")
@require_role()
def best_sellers():
    return jsonify(best_sellers_json(rankings()))


def get_seller(seller_id):
    seller = db.session.get(Seller, seller_id)
    if seller is None:
        raise ApiError("Seller not found.", 404)
    return seller


def reviews_json(seller):
    rows = db.session.execute(
        select(SellerReview, User.name)
        .join(User, SellerReview.reviewer_id == User.id)
        .where(SellerReview.seller_id == seller.id)
        .order_by(SellerReview.updated_at.desc(), SellerReview.id.desc())
    ).all()
    reviews = [
        {
            "id": review.id,
            "reviewer": name,
            "rating": review.rating,
            "comment": review.comment,
            "createdAt": local_iso(review.created_at),
            "updatedAt": local_iso(review.updated_at),
            "mine": review.reviewer_id == g.user.id,
        }
        for review, name in rows
    ]
    row = standing(seller.id)
    return {
        "average": round(sum(r["rating"] for r in reviews) / len(reviews), 1) if reviews else None,
        "count": len(reviews),
        "rank": row["rank"] if row else None,
        "outOf": row["outOf"] if row else None,
        "isBestSeller": bool(row and row["isBestSeller"]),
        "canReview": not g.user.is_seller,
        "mine": next((r for r in reviews if r["mine"]), None),
        "reviews": reviews,
    }


@bp.get("/sellers/<int:seller_id>/reviews")
@require_role()
def seller_reviews(seller_id):
    return jsonify(reviews_json(get_seller(seller_id)))


@bp.put("/sellers/<int:seller_id>/review")
@require_role("project_manager")
def save_review(seller_id):
    rating, comment = read_review()
    seller = get_seller(seller_id)
    review = db.session.scalar(
        select(SellerReview).where(SellerReview.seller_id == seller.id, SellerReview.reviewer_id == g.user.id)
    )
    at = now()
    if review is None:
        review = SellerReview(seller_id=seller.id, reviewer_id=g.user.id, created_at=at)
        db.session.add(review)
    review.rating = rating
    review.comment = comment
    review.updated_at = at
    try:
        db.session.commit()
    except IntegrityError:
        # The same review was saved twice at once; the other save won.
        db.session.rollback()
        raise ApiError("Your review was just saved from another window. Reload to see it.", 409)
    return jsonify(reviews_json(seller))


@bp.delete("/sellers/<int:seller_id>/review")
@require_role("project_manager")
def delete_review(seller_id):
    seller = get_seller(seller_id)
    review = db.session.scalar(
        select(SellerReview).where(SellerReview.seller_id == seller.id, SellerReview.reviewer_id == g.user.id)
    )
    if review is None:
        raise ApiError("You have not reviewed this seller.", 404)
    db.session.delete(review)
    db.session.commit()
    return jsonify(reviews_json(seller))
