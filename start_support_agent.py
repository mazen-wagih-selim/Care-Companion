"""Reliable launcher for Care Companion (Down Syndrome Support Agent) on port 8001.

Automatically uses the project .venv, prevents duplicate server processes,
handles startup errors clearly without closing the window silently, and opens
the live Care Companion UI directly in Google Chrome or Microsoft Edge.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _ensure_venv_python() -> None:
    venv_python = (
        ROOT / ".venv" / "Scripts" / "python.exe"
        if os.name == "nt"
        else ROOT / ".venv" / "bin" / "python"
    )
    if not venv_python.exists():
        return
    try:
        current = Path(sys.executable).resolve()
        desired = venv_python.resolve()
        if current != desired and os.environ.get("_CARE_COMPANION_VENV_REEXEC") != "1":
            env = dict(os.environ)
            env["_CARE_COMPANION_VENV_REEXEC"] = "1"
            code = subprocess.call([str(desired), str(Path(__file__).resolve()), *sys.argv[1:]], env=env)
            sys.exit(code)
    except SystemExit:
        raise
    except Exception:
        pass


if __name__ == "__main__":
    _ensure_venv_python()

import socket
import threading
import time
import traceback
import urllib.request
import webbrowser

APP_NAME = "Care Companion — Down Syndrome Support Agent"
HOST = "127.0.0.1"
PORT = 8001
TARGET_URL = f"http://{HOST}:{PORT}/agent"
HEALTH_URL = f"http://{HOST}:{PORT}/agent/api/health"


def open_in_chrome_or_edge(url: str) -> str:
    """Open URL directly in Google Chrome or Microsoft Edge (falls back to default browser)."""
    if os.name == "nt":
        candidates = [
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe",
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Google" / "Chrome" / "Application" / "chrome.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        ]
        for exe in candidates:
            if exe.exists():
                try:
                    subprocess.Popen([str(exe), url], close_fds=True)
                    return exe.name
                except Exception:
                    continue
    webbrowser.open(url)
    return "default-browser"


def _is_service_healthy(url: str, timeout: float = 2.5) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def _is_port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1.0)
        return sock.connect_ex((host, port)) == 0


def _wait_and_open_browser(health_url: str, target_url: str) -> None:
    deadline = time.time() + 45.0
    while time.time() < deadline:
        if _is_service_healthy(health_url, timeout=2.0):
            browser_used = open_in_chrome_or_edge(target_url)
            print(f"\n[READY] {APP_NAME} is live at: {target_url} (opened via {browser_used})")
            return
        time.sleep(0.4)


def _pause_if_interactive(no_pause: bool) -> None:
    if no_pause:
        return
    try:
        if sys.stdin and sys.stdin.isatty():
            input("\nPress Enter to close this window...")
    except Exception:
        pass


def main() -> int:
    _ensure_venv_python()
    os.chdir(ROOT)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    no_browser = "--no-browser" in sys.argv
    no_pause = "--no-pause" in sys.argv

    print("=" * 68)
    print(f"  {APP_NAME}")
    print(f"  Project Root : {ROOT}")
    print(f"  Python Env   : {sys.executable}")
    print(f"  Interface URL: {TARGET_URL}")
    print("=" * 68)

    # 1. Check if Care Companion is already running cleanly on port 8001
    if _is_service_healthy(HEALTH_URL):
        print(f"[INFO] {APP_NAME} is already running on {TARGET_URL}.")
        if not no_browser:
            browser_used = open_in_chrome_or_edge(TARGET_URL)
            print(f"[INFO] Opened {TARGET_URL} in {browser_used}. No duplicate server started.")
        return 0

    # 2. Check if another foreign/unhealthy process is holding port 8001
    if _is_port_in_use(HOST, PORT):
        print(f"[ERROR] Port {PORT} is already occupied by another process that is not responding to {HEALTH_URL}.")
        print(f"        Please close the conflicting process on port {PORT} and run this launcher again.")
        _pause_if_interactive(no_pause)
        return 1

    # 3. Start browser auto-opener once health check passes
    if not no_browser:
        opener = threading.Thread(
            target=_wait_and_open_browser,
            args=(HEALTH_URL, TARGET_URL),
            daemon=True,
        )
        opener.start()

    # 4. Start Uvicorn server cleanly
    import uvicorn

    print(f"[STARTING] Launching server on {TARGET_URL} ... (Press Ctrl+C to stop)")
    uvicorn.run(
        "app.agent_app:app",
        host=HOST,
        port=PORT,
        reload=False,
        log_level="info",
    )
    return 0


if __name__ == "__main__":
    no_pause_flag = "--no-pause" in sys.argv
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\n[STOPPED] Care Companion stopped by user.")
    except SystemExit:
        raise
    except Exception as exc:
        print("\n[FATAL ERROR] Care Companion failed to start:")
        print(f"  {type(exc).__name__}: {exc}\n")
        traceback.print_exc()
        _pause_if_interactive(no_pause_flag)
        raise SystemExit(1)
