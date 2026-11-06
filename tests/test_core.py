"""Tests for notes_keeper.core."""

import pytest

from notes_keeper.core import (
    append_note,
    get_topic_path,
    list_topics,
    normalize_topic,
)


def test_normalize_topic_basic():
    assert normalize_topic("Churn") == "churn"
    assert normalize_topic("To Dos") == "to-dos"
    assert normalize_topic("  ") == "inbox"


def test_normalize_topic_folds_accents():
    assert normalize_topic("Métricas") == "metricas"
    assert normalize_topic("Ação") == "acao"
    assert normalize_topic("Coração") == "coracao"


def test_get_topic_path_uses_slug(tmp_path):
    assert get_topic_path("To Dos", tmp_path) == tmp_path / "to-dos.md"


def test_append_note_creates_file_with_heading(tmp_path):
    path = append_note("churn", "first note", date_str="2026-11-05", data_dir=tmp_path)
    assert path == tmp_path / "churn.md"
    assert path.read_text(encoding="utf-8") == "# churn\n\n- 2026-11-05 — first note\n"


def test_append_note_appends_in_order(tmp_path):
    append_note("churn", "one", date_str="2026-11-04", data_dir=tmp_path)
    append_note("churn", "two", date_str="2026-11-05", data_dir=tmp_path)
    text = (tmp_path / "churn.md").read_text(encoding="utf-8")
    assert text.index("one") < text.index("two")


def test_append_note_empty_topic_goes_to_inbox(tmp_path):
    path = append_note("", "no topic", date_str="2026-11-05", data_dir=tmp_path)
    assert path == tmp_path / "inbox.md"
    assert path.read_text(encoding="utf-8").startswith("# Inbox\n\n")


def test_append_note_rejects_empty_content(tmp_path):
    with pytest.raises(ValueError):
        append_note("churn", "   ", data_dir=tmp_path)


def test_append_note_indents_multiline_content(tmp_path):
    path = append_note(
        "churn", "line one\nline two", date_str="2026-11-05", data_dir=tmp_path
    )
    assert "- 2026-11-05 — line one\n  line two\n" in path.read_text(encoding="utf-8")


def test_append_note_handles_file_without_trailing_newline(tmp_path):
    path = tmp_path / "churn.md"
    path.write_text("# churn\n\n- old note", encoding="utf-8")
    append_note("churn", "new note", date_str="2026-11-05", data_dir=tmp_path)
    text = path.read_text(encoding="utf-8")
    assert "- old note\n- 2026-11-05 — new note\n" in text


def test_list_topics_excludes_readme(tmp_path):
    append_note("churn", "x", data_dir=tmp_path)
    append_note("movies", "y", data_dir=tmp_path)
    (tmp_path / "README.md").write_text("# readme", encoding="utf-8")
    assert list_topics(tmp_path) == ["churn", "movies"]


def test_list_topics_returns_empty_when_dir_missing(tmp_path):
    assert list_topics(tmp_path / "missing") == []
