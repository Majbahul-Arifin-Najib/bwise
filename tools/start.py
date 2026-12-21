"""Runs Flask and the React app together. Press Ctrl+C to stop both.

Windows: double-click start.bat. Mac or Linux: python3 tools/start.py
"""
import os
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
VENV_PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
VITE = ROOT / "node_modules" / "vite" / "bin" / "vite.js"
API_PORT, WEB_PORT = 5000, 5173
URL = f"http://localhost:{WEB_PORT}"


def in_use(port):
    for family, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(family) as probe:
                probe.settimeout(0.5)
                if probe.connect_ex((host, port)) == 0:
                    return True
        except OSError:
            continue
    return False


def stop(process):
    if process.poll() is not None:
        return
    if os.name == "nt":
        # Python in a venv starts a second process, so the whole tree has to end.
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        process.terminate()
    process.wait(timeout=10)


def main():
    node = shutil.which("node")
    if not (node and VENV_PYTHON.exists() and VITE.exists() and (BACKEND / ".env").exists()):
        sys.exit("Run setup first.")
    for port in (API_PORT, WEB_PORT):
        if in_use(port):
            sys.exit(f"Port {port} is already in use. Is the app already running? Close it, then try again.")

    processes = []
    try:
        processes.append(
            subprocess.Popen(
                [str(VENV_PYTHON), "-m", "flask", "--app", "app", "run", "--port", str(API_PORT)], cwd=BACKEND
            )
        )
        processes.append(
            subprocess.Popen([node, str(VITE), "--port", str(WEB_PORT), "--strictPort"], cwd=ROOT)
        )
        # The first start after setup is slow while Python prepares the new packages.
        print("Starting BuildWise. The first time can take a minute or two.", flush=True)
        deadline = time.monotonic() + 180
        while not (in_use(API_PORT) and in_use(WEB_PORT)):
            if any(p.poll() is not None for p in processes):
                sys.exit("The app could not start. The message above says why.")
            if time.monotonic() > deadline:
                sys.exit("The app took too long to start. Try start.bat again.")
            time.sleep(0.5)
        print(f"\nBuildWise is running at {URL}\nKeep this window open. Press Ctrl+C to stop.\n", flush=True)
        if "--no-browser" not in sys.argv:
            webbrowser.open(URL)
        while all(p.poll() is None for p in processes):
            time.sleep(1)
        sys.exit("The app stopped. The message above says why.")
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        for process in processes:
            stop(process)


if __name__ == "__main__":
    main()
