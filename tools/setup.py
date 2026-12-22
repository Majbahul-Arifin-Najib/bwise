"""Gets the project ready to run. Safe to run again: finished steps are skipped or repeated harmlessly.

Windows: double-click setup.bat. Mac or Linux: python3 tools/setup.py
"""
import getpass
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
ENV_FILE = BACKEND / ".env"
VENV = BACKEND / ".venv"
VENV_PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
MIN_PASSWORD = 8


class SetupError(Exception):
    pass


def ask_secret(prompt):
    value = getpass.getpass(prompt) if sys.stdin.isatty() else input(prompt)
    return value.strip()


def run(step, *command, cwd=ROOT, env=None):
    print(f"\n== {step}", flush=True)
    if subprocess.run(command, cwd=cwd, env=env).returncode:
        raise SetupError(f"{step} failed. The message above says why.")


def flask(*args, env=None, capture=False):
    command = [str(VENV_PYTHON), "-m", "flask", "--app", "app", *args]
    return subprocess.run(command, cwd=BACKEND, env=env, capture_output=capture, text=True)


def find_npm():
    if sys.version_info < (3, 10):
        raise SetupError("Python 3.10 or newer is needed: https://www.python.org/downloads/")
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        raise SetupError("Node.js is not installed. Get the LTS version: https://nodejs.org/")
    version = subprocess.run([node, "--version"], capture_output=True, text=True).stdout
    major, minor = map(int, re.findall(r"\d+", version)[:2])
    if not ((major == 20 and minor >= 19) or (major == 22 and minor >= 12) or major > 22):
        raise SetupError(f"Node.js {version.strip()} is too old. Get the LTS version: https://nodejs.org/")
    return npm


def install_backend():
    works = VENV_PYTHON.exists() and not subprocess.run(
        [str(VENV_PYTHON), "-m", "pip", "--version"], capture_output=True
    ).returncode
    if not works:
        # A .venv copied from another computer does not work, so it is made again.
        run("Creating the Python environment", sys.executable, "-m", "venv", "--clear", str(VENV))
    run("Installing Python packages", str(VENV_PYTHON), "-m", "pip", "install", "-q",
        "--disable-pip-version-check", "-r", "requirements.txt", cwd=BACKEND)


SQLITE_URL = "sqlite:///bwise.db"


def read_env():
    return ENV_FILE.read_text(encoding="utf-8") if ENV_FILE.exists() else ""


def database_url(text):
    for line in text.splitlines():
        if line.startswith("DATABASE_URL="):
            return line.split("=", 1)[1].strip().strip("'\"")
    return ""


def with_database_url(text, url):
    """The .env text with DATABASE_URL set to url. SECRET_KEY, API keys and other lines are kept."""
    lines = text.splitlines()
    setting = f"DATABASE_URL='{url}'"
    for index, line in enumerate(lines):
        if line.startswith("DATABASE_URL="):
            lines[index] = setting
            break
    else:
        lines.insert(0, setting)
    if not any(line.startswith("SECRET_KEY=") and line.split("=", 1)[1].strip() for line in lines):
        lines = [line for line in lines if not line.startswith("SECRET_KEY=")]
        lines.insert(1, f"SECRET_KEY={secrets.token_hex(32)}")
    if not any(line.startswith("COOKIE_SECURE=") for line in lines):
        lines.append("COOKIE_SECURE=0")
    return "\n".join(lines) + "\n"


def ask_database(on_sqlite):
    print("\n== Database")
    if on_sqlite:
        print("This computer uses a SQLite file (backend/instance/bwise.db) instead of PostgreSQL.")
        print("To switch to PostgreSQL, enter its details below. Data added while on SQLite stays in that file.")
        print("Press Enter without typing anything to keep using SQLite.")
    else:
        print("BuildWise uses PostgreSQL. Enter the password you chose when installing it.")
        print("Press Enter without typing anything to use a SQLite file instead.")
    print("(On a Mac with Homebrew or Postgres.app there may be no password: paste a full address instead,")
    print(" for example postgresql://YOUR_MAC_USERNAME@localhost:5432/bwise)")
    answer = ask_secret("PostgreSQL password or address: ")
    if not answer:
        return None
    if answer.startswith(("postgres://", "postgresql://")):
        return answer
    return f"postgresql://postgres:{quote(answer, safe='')}@localhost:5432/bwise"


def connect_database():
    """Points backend/.env at PostgreSQL (or SQLite if the user chooses) and creates the database."""
    before = read_env()
    current = database_url(before)
    if not current or current.startswith("sqlite"):
        chosen = ask_database(on_sqlite=bool(current))
        if chosen is None:
            chosen = current or SQLITE_URL
            print("Using SQLite." if not current else "Keeping SQLite.")
        if chosen != current:
            ENV_FILE.write_text(with_database_url(before, chosen), encoding="utf-8")
    if flask("create-db").returncode:
        if read_env() != before:
            # Put the old settings back, so a wrong password does not lose them.
            if before:
                ENV_FILE.write_text(before, encoding="utf-8")
            else:
                ENV_FILE.unlink()
            raise SetupError(
                "Could not connect to PostgreSQL. Check that it is running and the password or address "
                "is right, then run setup again."
            )
        raise SetupError("Could not use the database. Check DATABASE_URL in backend/.env, then run setup again.")
    if flask("init-db").returncode:
        raise SetupError("Could not create the tables.")


def add_sample_data():
    missing = flask("needs-demo", capture=True)
    if missing.returncode:
        raise SetupError(missing.stderr.strip() or "Could not read the database.")
    if missing.stdout.strip() != "yes":
        add_more_sample_data()
        return
    print("\n== Sample data")
    print(f"Choose a password for the sample accounts ({MIN_PASSWORD} or more characters).")
    password = ask_secret("Password for sample accounts: ")
    if len(password) < MIN_PASSWORD:
        raise SetupError(f"The password needs {MIN_PASSWORD} or more characters. Run setup again.")
    env = os.environ | {"DEMO_PASSWORD": password}
    if flask("seed-demo", env=env).returncode:
        raise SetupError("Could not add the sample data.")
    old_data = ROOT / "buildwise.db"
    if old_data.exists() and flask("import-sqlite", str(old_data), env=env).returncode:
        raise SetupError("Could not import buildwise.db.")


def add_more_sample_data():
    """Sellers added later for price comparison and offers, for databases set up before them."""
    missing = flask("needs-more-demo", capture=True)
    if missing.returncode:
        raise SetupError(missing.stderr.strip() or "Could not read the database.")
    if missing.stdout.strip() != "yes":
        print("Sample data is already there.")
        return
    print("\n== More sample data")
    print(f"Two sample sellers are new. Choose a password for them ({MIN_PASSWORD} or more characters).")
    password = ask_secret("Password for the new sample accounts: ")
    if len(password) < MIN_PASSWORD:
        raise SetupError(f"The password needs {MIN_PASSWORD} or more characters. Run setup again.")
    if flask("seed-more-demo", env=os.environ | {"DEMO_PASSWORD": password}).returncode:
        raise SetupError("Could not add the sample data.")


def main():
    npm = find_npm()
    install_backend()
    connect_database()
    add_sample_data()
    # Member-3: sample star reviews for the best sellers page. Skipped when reviews already exist.
    if flask("seed-reviews").returncode:
        raise SetupError("Could not add the sample reviews.")
    run("Installing the front end", npm, "ci", "--no-fund", "--no-audit")
    start = "double-click start.bat" if os.name == "nt" else "run: python3 tools/start.py"
    print(f"\nSetup is done. To open the app, {start}.")


if __name__ == "__main__":
    try:
        main()
    except SetupError as error:
        sys.exit(f"\nSetup stopped: {error}")
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nSetup cancelled.")
