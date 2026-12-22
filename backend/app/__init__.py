import os
import re
from datetime import timedelta

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from sqlalchemy import event
from sqlalchemy.engine import Engine
from werkzeug.exceptions import HTTPException

from .models import db


@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    if dbapi_connection.__class__.__module__.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


class ApiError(Exception):
    """An error the client should see. `fields` maps form field names to messages."""

    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.fields = fields or {}


def _database_url(url):
    # Settings pasted into a hosting dashboard often keep quotes or a "psql '...'" around the address.
    url = (url or "").strip()
    found = re.search(r"postgres(?:ql)?://[^\s'\"`]+", url)
    if found:
        url = found.group(0)
    url = url.strip("'\"")
    # SQLAlchemy needs the driver named; hosts usually hand out a plain postgres:// URL.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def _missing_settings(missing):
    """Says which settings are missing. On Vercel it also says where it looked, with names only, never values."""
    names = " and ".join(missing)
    if not os.environ.get("VERCEL"):
        return f"Set {names} in backend/.env (see backend/.env.example)."
    state = "; ".join(f"{name} is {'empty' if name in os.environ else 'not set'}" for name in missing)
    similar = sorted(
        name for name in os.environ
        if re.search(r"DATABASE|POSTGRES|SECRET|NEON|(^|_)PG", name, re.I) and not name.startswith(("AWS_", "VERCEL_"))
    )
    seen = f" Similar names it can see: {', '.join(similar)}." if similar else ""
    return (
        f"{state} for this Vercel deployment, which is a {os.environ.get('VERCEL_ENV', 'unknown')} deployment. "
        f"In the project's Settings > Environment Variables, add {names} for that environment, then redeploy.{seen}"
    )


def create_app(config=None):
    load_dotenv()
    config = config or {}
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=_database_url(
            config.get("DATABASE_URL") or os.environ.get("DATABASE_URL", "")
        ),
        SECRET_KEY=(config.get("SECRET_KEY") or os.environ.get("SECRET_KEY", "")).strip().strip("'\""),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        # Hosted databases such as Neon close idle connections; check each one before use.
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "pool_recycle": 300},
        MAX_CONTENT_LENGTH=1024 * 1024,
        TESTING=config.get("TESTING", False),
    )
    missing = [name for name, key in (("DATABASE_URL", "SQLALCHEMY_DATABASE_URI"), ("SECRET_KEY", "SECRET_KEY"))
               if not app.config[key]]
    if missing:
        raise RuntimeError(_missing_settings(missing))
    db.init_app(app)

    from . import advice, auth, cli, costs, designs_, estimations, marketplace, messages, offers, products, projects
    # Member-3: requirements (1.3), nearby sellers (2.3), dashboards (3.5), reviews and best sellers (3.6)
    from . import dashboards, nearby, requirements, reviews

    app.register_blueprint(auth.bp)
    app.register_blueprint(projects.bp)
    app.register_blueprint(products.bp)
    app.register_blueprint(costs.bp)
    app.register_blueprint(marketplace.bp)
    app.register_blueprint(messages.bp)
    app.register_blueprint(estimations.bp)
    app.register_blueprint(offers.bp)
    app.register_blueprint(advice.bp)
    app.register_blueprint(designs_.bp)
    app.register_blueprint(requirements.bp)
    app.register_blueprint(nearby.bp)
    app.register_blueprint(reviews.bp)
    app.register_blueprint(dashboards.bp)
    cli.register(app)

    @app.before_request
    def block_cross_site_writes():
        # Other sites cannot send this header without permission, so it stops forged requests.
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            if request.headers.get("X-Requested-With") != "fetch":
                raise ApiError("Missing X-Requested-With header.", 403)

    @app.errorhandler(ApiError)
    def api_error(error):
        return jsonify(error=error.message, fields=error.fields), error.status

    @app.errorhandler(413)
    def too_large(error):
        message = "The file is too large. The limit is 1 MB."
        return jsonify(error=message, fields={"file": message}), 413

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description, fields={}), error.code

    @app.errorhandler(Exception)
    def unexpected_error(error):
        app.logger.exception("Unexpected error")
        return jsonify(error="Something went wrong on the server.", fields={}), 500

    return app
