"""Vercel starts the backend from here (see "services" in vercel.json)."""
import sys
from pathlib import Path

from flask import Flask, jsonify

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _start():
    try:
        from app import create_app

        return create_app()
    except Exception as error:  # noqa: BLE001
        # Instead of crashing, answer every request with what to fix, so the site shows it.
        # Only our own setup messages are shown; other errors could contain the database address.
        print(f"BuildWise could not start: {type(error).__name__}: {error}", flush=True)
        detail = str(error) if isinstance(error, RuntimeError) else (
            f"{type(error).__name__}. Check DATABASE_URL and SECRET_KEY in the Vercel project's "
            "Environment Variables (no quotes around the values), then redeploy. The Logs tab has the details."
        )
        fallback = Flask(__name__)

        @fallback.route("/", defaults={"path": ""}, methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
        @fallback.route("/<path:path>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
        def setup_problem(path):
            return jsonify(error=f"The server could not start: {detail}", fields={}), 503

        return fallback


app = _start()
