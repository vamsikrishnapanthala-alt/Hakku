"""A short fingerprint of the code, so the starter can tell an older running copy from this one."""
from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE_SUFFIXES = (".py", ".json", ".js", ".html", ".css")


def code_version(root: Path = ROOT) -> str:
    digest = hashlib.sha256()
    for folder in ("app", "static"):
        for path in sorted((root / folder).rglob("*")):
            if path.is_file() and path.suffix in CODE_SUFFIXES:
                digest.update(path.relative_to(root).as_posix().encode())
                digest.update(path.read_bytes())
    return digest.hexdigest()[:12]
