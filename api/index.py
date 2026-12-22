"""Vercel entry point: runs the Flask API in backend/app as one Vercel Function.

vercel.json sends every /api/... request here. Flask sees the original path, such as /api/projects.
Settings come from the Vercel project's environment variables (DATABASE_URL, SECRET_KEY and so on).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from flask import Flask, jsonify  # noqa: E402

try:
    from app import create_app  # noqa: E402

    app = create_app()
except Exception as error:  # noqa: BLE001
    # Instead of crashing, answer every request with what to fix, so the site shows it.
    # Only our own setup messages are shown; other errors could contain the database address.
    print(f"BuildWise could not start: {type(error).__name__}: {error}", flush=True)
    detail = str(error) if isinstance(error, RuntimeError) else (
        f"{type(error).__name__}. Check DATABASE_URL and SECRET_KEY in the Vercel project's "
        "Environment Variables (no quotes around the values), then redeploy. The Logs tab has the details."
    )
    app = Flask(__name__)

    @app.route("/", defaults={"path": ""}, methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    @app.route("/<path:path>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def setup_problem(path):
        return jsonify(error=f"The server could not start: {detail}", fields={}), 503
