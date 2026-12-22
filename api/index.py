"""Vercel entry point: runs the Flask API in backend/app as one Vercel Function.

vercel.json sends every /api/... request here. Flask sees the original path, such as /api/projects.
Settings come from the Vercel project's environment variables (DATABASE_URL, SECRET_KEY and so on).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import create_app  # noqa: E402

app = create_app()
