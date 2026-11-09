"""Tests for the CLI test-mode helpers."""

from pathlib import Path

from notes_keeper.cli import DEFAULT_TEST_DIR, parse_args
from notes_keeper.cli import test_notes_dir as resolve_test_notes_dir


def test_parse_args_defaults_to_real_notes():
    assert parse_args([]).test is False


def test_parse_args_accepts_test_flag():
    assert parse_args(["--test"]).test is True


def test_test_notes_dir_uses_env_override(monkeypatch, tmp_path: Path):
    target = tmp_path / "scratch"
    monkeypatch.setenv("NOTES_KEEPER_TEST_DIR", str(target))

    assert resolve_test_notes_dir() == target.resolve()


def test_test_notes_dir_defaults_outside_the_vault(monkeypatch):
    monkeypatch.delenv("NOTES_KEEPER_TEST_DIR", raising=False)

    resolved = resolve_test_notes_dir()

    assert resolved == Path(DEFAULT_TEST_DIR).expanduser().resolve()
    assert "notes/notes-keeper" not in str(resolved)
