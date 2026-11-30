"""Start Hakku on your own computer with one command.

    python -m app.launch          (start-windows.bat runs this for you)

1. Downloads the app's parts into the .deps folder next to this code (first run
   only). Nothing else in your Python installation is changed.
2. Asks once for your Sarvam API key, checks that Sarvam accepts it, and keeps
   it in the .env file on this computer.
3. Starts Hakku on http://localhost:3000 and opens it in Chrome.
"""
from __future__ import annotations

import asyncio
import hashlib
import http.client
import json
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
DEPS = ROOT / ".deps"
STAMP = DEPS / ".hakku-stamp"
ENV_FILE = ROOT / ".env"
REQUIREMENTS = ROOT / "requirements.txt"
KEY = "SARVAM_API_KEY"
FIRST_PORT = 3000


def say(line: str = "") -> None:
    print(("  " + line) if line else "", flush=True)


# ---------------------------------------------------------------- the app's parts
def wanted_stamp() -> str:
    """Changes whenever requirements.txt or the Python version changes."""
    digest = hashlib.sha256(REQUIREMENTS.read_bytes())
    digest.update(sys.version.encode())
    return digest.hexdigest()[:16]


def packages_ready() -> bool:
    try:
        return STAMP.read_text().strip() == wanted_stamp()
    except OSError:
        return False


def install_packages() -> bool:
    say("First run: downloading the app's parts (about 15 MB, 1 to 3 minutes)...")
    say()
    cmd = [
        sys.executable, "-m", "pip", "install",
        "--disable-pip-version-check", "--no-warn-script-location",
        "--upgrade", "--target", str(DEPS), "-r", str(REQUIREMENTS),
    ]
    if subprocess.call(cmd) != 0:
        say()
        say("Could not download the app's parts. Check the internet connection")
        say("(campus Wi-Fi sometimes blocks this: try a phone hotspot), then start again.")
        return False
    STAMP.write_text(wanted_stamp())
    say()
    return True


def use_packages() -> None:
    for path in (str(ROOT), str(DEPS)):
        if path in sys.path:
            sys.path.remove(path)
        sys.path.insert(0, path)          # .deps first, then this folder


# ---------------------------------------------------------------- Sarvam key in .env
def read_env(path: Optional[Path] = None) -> List[str]:
    try:
        return (path or ENV_FILE).read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return []


def key_in(lines: List[str]) -> str:
    """The Sarvam key in these .env lines, or "" if it is missing or still the placeholder."""
    for line in lines:
        name, sep, value = line.strip().partition("=")
        if sep and name.strip() == KEY:
            value = clean(value)
            return "" if value.startswith("your-") else value
    return ""


def with_key(lines: List[str], key: str) -> List[str]:
    """The same .env lines with the Sarvam key set; added at the top if it was missing."""
    out, done = [], False
    for line in lines:
        if line.strip().partition("=")[0].strip() == KEY:
            if not done:
                out.append(f"{KEY}={key}")
                done = True
            continue
        out.append(line)
    if not done:
        out.insert(0, f"{KEY}={key}")
    return out


def clean(text: str) -> str:
    return text.strip().strip('"').strip("'").strip()


def masked(key: str) -> str:
    return f"{key[:4]}...{key[-3:]}" if len(key) > 10 else "***"


def ask_key() -> str:
    say()
    say("Paste your Sarvam API key here and press Enter.")
    say("(Ctrl+V or right-click pastes. Press Enter alone to skip.)")
    try:
        return clean(input("  Sarvam key: "))
    except EOFError:
        return ""


def check_sarvam() -> Tuple[str, str]:
    """Ask Sarvam for one Telugu word: ('ok' | 'rejected' | 'unreachable' | 'missing', detail)."""
    from app import ai

    try:
        asyncio.run(ai.speak("నమస్కారం", "te-IN"))
        return "ok", ""
    except ai.KeyNotSet:
        return "missing", ""
    except Exception as exc:  # a refused key, or no internet
        status = getattr(getattr(exc, "response", None), "status_code", None)
        if status in (401, 403):
            return "rejected", f"HTTP {status}"
        return "unreachable", str(exc) or exc.__class__.__name__


def setup_key() -> None:
    lines = read_env()
    key = key_in(lines)
    typed = False
    for _ in range(3):
        if not key:
            key = ask_key()
            if not key:
                os.environ[KEY] = ""          # so a refused key in .env is not used either
                say("Skipped: Hakku will use the browser's own voice. Start again to add a key.")
                return
            typed = True
        os.environ[KEY] = key
        say("Checking the key with Sarvam...")
        status, detail = check_sarvam()
        if status == "rejected":
            say(f"Sarvam did not accept the key {masked(key)} ({detail}).")
            say("Copy it again from dashboard.sarvam.ai (API keys) and paste it below.")
            key = ""
            continue
        if typed:
            ENV_FILE.write_text("\n".join(with_key(lines, key)) + "\n", encoding="utf-8")
            say("Saved in the .env file in this folder. It stays on this computer.")
        if status == "ok":
            say(f"Sarvam key works ({masked(key)}): Telugu voice is on.")
        else:
            say(f"Could not reach Sarvam right now ({detail}).")
            say("Hakku starts anyway and uses the browser's voice until Sarvam answers.")
        return
    os.environ[KEY] = ""
    say("Starting without Sarvam: Hakku will use the browser's own voice.")


# ---------------------------------------------------------------- server and browser
def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def get_json(port: int, path: str, timeout: float = 2.0) -> Optional[dict]:
    """GET from this computer directly, never through a proxy."""
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
        conn.request("GET", path)
        res = conn.getresponse()
        body = res.read()
        conn.close()
        return json.loads(body) if res.status == 200 else None
    except (OSError, ValueError, http.client.HTTPException):
        return None


def hakku_on(port: int) -> bool:
    return (get_json(port, "/api/health") or {}).get("ok") is True


def free_port(start: int = FIRST_PORT, tries: int = 10) -> int:
    for port in range(start, start + tries):
        if not port_open(port):
            return port
    raise SystemExit(f"Ports {start} to {start + tries - 1} are all busy. Restart the computer and try again.")


def find_chrome() -> Optional[str]:
    if os.name != "nt":
        return None
    for base in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        folder = os.environ.get(base)
        if folder:
            chrome = Path(folder) / "Google" / "Chrome" / "Application" / "chrome.exe"
            if chrome.exists():
                return str(chrome)
    return None


def open_browser(url: str) -> None:
    chrome = find_chrome()
    if chrome:
        try:
            subprocess.Popen([chrome, url])
            return
        except OSError:
            pass
    webbrowser.open(url)


def open_when_ready(port: int, url: str) -> None:
    for _ in range(120):
        if hakku_on(port):
            say()
            say("-" * 54)
            say(f"Hakku is running:  {url}")
            say("Keep this window open. Closing it stops Hakku.")
            say("-" * 54)
            open_browser(url)
            return
        time.sleep(0.5)
    say(f"Hakku is slow to start. Try opening {url} in Chrome.")


def main() -> int:
    os.chdir(ROOT)
    say("Hakku: starting on this computer")
    say()
    if hakku_on(FIRST_PORT):
        url = f"http://localhost:{FIRST_PORT}"
        say(f"Hakku is already running. Opening {url}")
        open_browser(url)
        return 0
    if not packages_ready() and not install_packages():
        return 1
    use_packages()
    setup_key()
    port = free_port()
    url = f"http://localhost:{port}"
    threading.Thread(target=open_when_ready, args=(port, url), daemon=True).start()

    import uvicorn
    from app.main import app

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
