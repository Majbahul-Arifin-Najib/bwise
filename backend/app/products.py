import re

from flask import Blueprint, g, jsonify
from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload

from . import ApiError
from .auth import require_role
from .codes import next_code
from .models import ItemMatch, Product, ProductPrice, Seller, db, now
from .validation import OPTIONS, read_product

bp = Blueprint("products", __name__, url_prefix="/api/products")


def sku_prefix(seller, category):
    """'KT-CEM-' for cement sold by Karim Traders."""
    initials = "".join(word[0] for word in re.findall(r"[A-Za-z0-9]+", seller.shop_name)[:2])
    code = OPTIONS["categories"][seller.seller_type][category]
    return f"{(initials or 'P').upper()}-{code}-"


def add_product(seller, values, at=None):
    """Adds a product with its first price. The caller commits."""
    at = at or now()
    db.session.execute(select(Seller.id).where(Seller.id == seller.id).with_for_update())
    product = Product(
        seller_id=seller.id,
        sku=next_code(sku_prefix(seller, values["category"]), Product.sku, Product.seller_id == seller.id),
        updated_at=at,
        **values,
    )
    product.prices.append(ProductPrice(price=values["price"], at=at))
    db.session.add(product)
    db.session.flush()
    return product


def get_product(sku):
    product = db.session.scalar(
        select(Product)
        .where(Product.seller_id == g.user.seller.id, Product.sku == sku)
        .with_for_update()
    )
    if product is None:
        raise ApiError("Product not found.", 404)
    return product


@bp.get("")
@require_role("seller")
def list_products():
    products = db.session.scalars(
        select(Product)
        .where(Product.seller_id == g.user.seller.id)
        .options(selectinload(Product.prices))
        .order_by(Product.id.desc())
    )
    return jsonify([product.to_json() for product in products])


@bp.post("")
@require_role("seller")
def create_product():
    product = add_product(g.user.seller, read_product(g.user.account_type))
    db.session.commit()
    return jsonify(product.to_json()), 201


@bp.put("/<sku>")
@require_role("seller")
def update_product(sku):
    values = read_product(g.user.account_type)
    product = get_product(sku)
    changed = {key for key, value in values.items() if getattr(product, key) != value}
    if changed:
        at = now()
        if "price" in changed:
            product.prices.append(ProductPrice(price=values["price"], at=at))
        for key, value in values.items():
            setattr(product, key, value)
        product.updated_at = at
        db.session.flush()
        db.session.refresh(product)
    db.session.commit()
    return jsonify(product.to_json())


@bp.delete("/<sku>")
@require_role("seller")
def delete_product(sku):
    product = get_product(sku)
    db.session.execute(delete(ItemMatch).where(ItemMatch.product_id == product.id))
    db.session.delete(product)
    db.session.commit()
    return "", 204
