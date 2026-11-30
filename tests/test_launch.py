"""The one-click starter: .env handling, key checks and port choice."""
import socket

from app import launch


def test_key_in_ignores_placeholder_comments_and_quotes():
    assert launch.key_in(["SARVAM_API_KEY=your-sarvam-api-key"]) == ""
    assert launch.key_in(["# SARVAM_API_KEY=sk_real_123456"]) == ""
    assert launch.key_in(["ANTHROPIC_API_KEY=x", ' SARVAM_API_KEY = "sk_real_123456" ']) == "sk_real_123456"
    assert launch.key_in([]) == ""


def test_with_key_replaces_once_and_keeps_other_lines():
    lines = ["# keys", "SARVAM_API_KEY=your-sarvam-api-key", "ANTHROPIC_API_KEY=abc", "SARVAM_API_KEY=old"]
    assert launch.with_key(lines, "sk_new") == ["# keys", "SARVAM_API_KEY=sk_new", "ANTHROPIC_API_KEY=abc"]
    assert launch.with_key(["ANTHROPIC_API_KEY=abc"], "sk_new") == ["SARVAM_API_KEY=sk_new", "ANTHROPIC_API_KEY=abc"]


def test_read_env_handles_notepad_bom(tmp_path):
    env = tmp_path / ".env"
    env.write_bytes("﻿SARVAM_API_KEY=sk_from_notepad\n".encode("utf-8"))
    assert launch.key_in(launch.read_env(env)) == "sk_from_notepad"


def test_rejected_key_asks_again_then_saves(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("SARVAM_API_KEY=sk_wrong_key_1\nANTHROPIC_API_KEY=abc\n")
    monkeypatch.setattr(launch, "ENV_FILE", env)
    monkeypatch.setenv("SARVAM_API_KEY", "restored-after-test")
    answers = iter(["sk_right_key_2"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    results = iter([("rejected", "HTTP 403"), ("ok", "")])
    monkeypatch.setattr(launch, "check_sarvam", lambda: next(results))
    launch.setup_key()
    assert env.read_text() == "SARVAM_API_KEY=sk_right_key_2\nANTHROPIC_API_KEY=abc\n"


def test_skipping_after_a_rejected_key_turns_sarvam_off(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("SARVAM_API_KEY=sk_wrong_key_1\n")
    monkeypatch.setattr(launch, "ENV_FILE", env)
    monkeypatch.setenv("SARVAM_API_KEY", "restored-after-test")
    monkeypatch.setattr("builtins.input", lambda prompt="": "")
    monkeypatch.setattr(launch, "check_sarvam", lambda: ("rejected", "HTTP 401"))
    launch.setup_key()
    assert launch.os.environ["SARVAM_API_KEY"] == ""


def test_free_port_skips_a_busy_port():
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        assert launch.free_port(port, 5) != port


def test_masked_never_shows_the_whole_key():
    assert launch.masked("sk_abcdefghijklmnop") == "sk_a...nop"
    assert launch.masked("short") == "***"


def _zip(files):
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr("Hakku-main/" + name, data)
    return buf.getvalue()


def test_updates_only_touch_app_static_and_requirements(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "same.py").write_text("x = 1\n")
    archive = _zip({
        "app/same.py": "x = 1\n",            # unchanged: skipped
        "app/main.py": "new\n",              # changed: taken
        "static/app.js": "js\n",             # new file: taken
        "requirements.txt": "fastapi\n",     # taken
        "start-windows.bat": "@echo off\n",  # never replaced while it runs
        ".env": "SARVAM_API_KEY=x\n",        # never touched
        "app/../../evil.txt": "no\n",        # outside the folder: refused
    })
    assert sorted(launch.updated_files(archive, tmp_path)) == ["app/main.py", "requirements.txt", "static/app.js"]


def test_no_update_without_the_switch(monkeypatch):
    monkeypatch.delenv("HAKKU_AUTO_UPDATE", raising=False)
    assert launch.self_update() is False


def test_speech_to_text_failure_still_saves_a_working_key(tmp_path, monkeypatch, capsys):
    env = tmp_path / ".env"
    monkeypatch.setattr(launch, "ENV_FILE", env)
    monkeypatch.setenv("SARVAM_API_KEY", "restored-after-test")
    monkeypatch.setattr("builtins.input", lambda prompt="": "sk_good_key_123")
    monkeypatch.setattr(launch, "check_sarvam", lambda: ("no_stt", "Sarvam speech-to-text answered 400: bad file"))
    launch.setup_key()
    assert env.read_text() == "SARVAM_API_KEY=sk_good_key_123\n"
    assert "answered 400: bad file" in capsys.readouterr().out


def test_code_version_changes_with_the_code(tmp_path):
    from app.version import code_version

    (tmp_path / "app").mkdir()
    (tmp_path / "static").mkdir()
    (tmp_path / "app" / "main.py").write_text("a = 1\n")
    (tmp_path / "static" / "app.js").write_text("x;\n")
    first = code_version(tmp_path)
    (tmp_path / "app" / "__pycache__").mkdir()
    (tmp_path / "app" / "__pycache__" / "main.cpython-314.pyc").write_bytes(b"\0")
    assert code_version(tmp_path) == first          # caches don't count
    (tmp_path / "static" / "app.js").write_text("y;\n")
    assert code_version(tmp_path) != first


def test_health_reports_the_running_version():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.version import code_version

    assert TestClient(app).get("/api/health").json() == {"ok": True, "version": code_version()}
