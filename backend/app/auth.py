from functools import wraps

from flask import Blueprint, g, jsonify, session
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from . import ApiError
from .models import Seller, User, db
from .validation import read_credentials, read_registration

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

# Checked when the email is unknown, so both cases take the same time.
_DUMMY_HASH = generate_password_hash("no such user")


def find_user(email):
    return db.session.scalar(select(User).where(func.lower(User.email) == email.lower()))


def add_user(values, password, **shop):
    """Adds a user, plus a shop for sellers. The caller commits."""
    user = User(
        name=values["name"],
        email=values["email"],
        account_type=values["account_type"],
        password_hash=generate_password_hash(password),
    )
    if user.is_seller:
        user.seller = Seller(
            shop_name=user.name,
            seller_type=user.account_type,
            email=user.email,
            area=values["area"],
            shop_address=values["shop_address"],
            **shop,
        )
    db.session.add(user)
    return user


def require_role(role=None):
    """Allows only signed-in users, of this role if given, and puts the user on `g.user`."""

    def decorate(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = db.session.get(User, session.get("user_id", 0))
            if user is None:
                raise ApiError("Please log in.", 401)
            if role and user.is_seller != (role == "seller"):
                raise ApiError("Your account cannot do this.", 403)
            g.user = user
            return view(*args, **kwargs)

        return wrapped

    return decorate


def start_session(user):
    session.clear()
    session["user_id"] = user.id
    session.permanent = True


@bp.post("/register")
def register():
    values, password = read_registration()
    user = add_user(values, password)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        message = "An account with this email already exists."
        raise ApiError(message, 409, {"email": message})
    start_session(user)
    return jsonify(user.to_json()), 201


@bp.post("/login")
def login():
    email, password = read_credentials()
    user = find_user(email)
    matches = check_password_hash(user.password_hash if user else _DUMMY_HASH, password)
    if not user or not matches:
        raise ApiError("Email or password is incorrect.", 401)
    start_session(user)
    return jsonify(user.to_json())


@bp.post("/logout")
def logout():
    session.clear()
    return "", 204


@bp.get("/me")
def me():
    """The signed-in user, or null. Not an error: the app asks this on every page load."""
    user = db.session.get(User, session.get("user_id", 0))
    return jsonify(user.to_json() if user else None)
