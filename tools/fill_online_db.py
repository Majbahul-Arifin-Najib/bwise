"""Fills an online PostgreSQL database (such as Neon) with the tables and sample data, for the Vercel site.

Mac or Linux: python3 tools/fill_online_db.py      Windows: py tools\\fill_online_db.py
It asks for the database address without showing it, so there is nothing to quote and nothing is saved
in the terminal history. Run setup first, so backend/.venv exists. Safe to run again.
"""
import getpass
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
MIN_PASSWORD = 8
# Optional: paste the address into this file instead of the Terminal. Git ignores it.
ADDRESS_FILE = BACKEND / ".env.online"


def main():
    if not PYTHON.exists():
        sys.exit("Run setup first: python3 tools/setup.py")
    if ADDRESS_FILE.exists() and any(
        "://" in line and not line.lstrip().startswith("#")
        for line in ADDRESS_FILE.read_text(encoding="utf-8").splitlines()
    ):
        print(f"Reading the address from backend/{ADDRESS_FILE.name}")
        lines = ADDRESS_FILE.read_text(encoding="utf-8").splitlines()
        pasted = "\n".join(line for line in lines if not line.lstrip().startswith("#"))
    else:
        print("Paste the online database address and press Enter.")
        print("It stays hidden while you paste, because it contains the database password.")
        pasted = getpass.getpass("Address: ")
    # Neon's "Copy snippet" can add text around the address, such as psql '...' or DATABASE_URL='...'.
    found = re.search(r"postgres(?:ql)?://[^\s'\"`]+", pasted)
    if not found:
        sys.exit(
            "No postgresql:// address was found in what you pasted. In Neon choose Connect, keep "
            "'Connection string' selected, press Copy snippet, then run this again."
        )
    url = found.group(0)
    host = urlsplit(url).hostname or ""
    if host in ("localhost", "127.0.0.1", "::1"):
        sys.exit("That is a database on this computer. Paste the online (Neon) address instead.")
    print(f"Got it: the database at {host}")
    password = getpass.getpass(f"Choose a password for the sample accounts ({MIN_PASSWORD} or more characters): ")
    if len(password) < MIN_PASSWORD:
        sys.exit(f"The password needs {MIN_PASSWORD} or more characters. Run this again.")

    # These settings win over backend/.env, so the commands below use the online database.
    env = os.environ | {"DATABASE_URL": url, "SECRET_KEY": "setup", "DEMO_PASSWORD": password}
    for command in ("init-db", "seed-demo", "seed-reviews"):
        print(f"\n== {command}", flush=True)
        result = subprocess.run([str(PYTHON), "-m", "flask", "--app", "app", command], cwd=BACKEND, env=env)
        if result.returncode and command != "seed-demo":
            sys.exit(
                f"\n{command} failed. The message above says why. If it cannot connect, copy the address "
                "again from Neon (the project may have a new password), check the internet, and run this again."
            )
    print("\nThe online database is ready. On the website, log in with a sample account, such as")
    print("rahman@buildwise.example, and the password you just chose.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nCancelled.")
