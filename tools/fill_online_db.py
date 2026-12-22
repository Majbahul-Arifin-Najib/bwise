"""Fills an online PostgreSQL database (such as Neon) with the tables and sample data, for the Vercel site.

Mac or Linux: python3 tools/fill_online_db.py      Windows: py tools\\fill_online_db.py
It asks for the database address without showing it, so there is nothing to quote and nothing is saved
in the terminal history. Run setup first, so backend/.venv exists. Safe to run again.
"""
import getpass
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
MIN_PASSWORD = 8


def main():
    if not PYTHON.exists():
        sys.exit("Run setup first: python3 tools/setup.py")
    url = getpass.getpass("Paste the online database address (postgresql://...) and press Enter: ")
    url = url.strip().strip("'\"")
    if not url.startswith(("postgresql://", "postgres://")):
        sys.exit("That is not a postgresql:// address. Copy it again from Neon (Connect, then Copy snippet).")
    if "@localhost" in url or "@127.0.0.1" in url:
        sys.exit("That is a database on this computer. Paste the online (Neon) address instead.")
    password = getpass.getpass(f"Choose a password for the sample accounts ({MIN_PASSWORD} or more characters): ")
    if len(password) < MIN_PASSWORD:
        sys.exit(f"The password needs {MIN_PASSWORD} or more characters. Run this again.")

    # These settings win over backend/.env, so the commands below use the online database.
    env = os.environ | {"DATABASE_URL": url, "SECRET_KEY": "setup", "DEMO_PASSWORD": password}
    for command in ("init-db", "seed-demo", "seed-reviews"):
        print(f"\n== {command}", flush=True)
        result = subprocess.run([str(PYTHON), "-m", "flask", "--app", "app", command], cwd=BACKEND, env=env)
        if result.returncode and command != "seed-demo":
            sys.exit(f"\n{command} failed. The message above says why.")
    print("\nThe online database is ready. On the website, log in with a sample account, such as")
    print("rahman@buildwise.example, and the password you just chose.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nCancelled.")
