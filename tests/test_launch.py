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
