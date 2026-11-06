"""Core logic for notes-keeper.

Pure Python. Appends Markdown notes to one file per topic, stored locally.
No MCP, no LLM, no git.
"""

from __future__ import annotations

import os
import re
import unicodedata
from datetime import date
from pathlib import Path
from typing import Optional


# Default data directory relative to the current working directory
DEFAULT_DATA_DIR = Path("notes-keeper-data")

INBOX_TOPIC = "inbox"


def get_data_dir() -> Path:
    """Get the notes data directory from the environment or the default."""
    env_dir = os.environ.get("NOTES_KEEPER_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return DEFAULT_DATA_DIR.resolve()


def normalize_topic(topic: str) -> str:
    """Normalize a topic name to a filesystem-safe slug.

    Accents are folded before slugging, so Portuguese names stay readable:
        "Métricas" -> "metricas"
        "Ação"     -> "acao"
        "Churn"    -> "churn"
        "To Dos"   -> "to-dos"

    An empty or all-symbol topic falls back to "inbox".
    """
    decomposed = unicodedata.normalize("NFKD", topic)
    ascii_text = decomposed.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.strip().lower()).strip("-")
    return slug or INBOX_TOPIC


def get_topic_path(topic: str, data_dir: Optional[Path] = None) -> Path:
    """Return the Markdown file path for a topic."""
    data_dir = data_dir or get_data_dir()
    return data_dir / f"{normalize_topic(topic)}.md"


def _create_topic_file(path: Path, topic: str) -> None:
    """Create the topic file with a title heading if it does not exist."""
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    title = topic.strip() or "Inbox"
    path.write_text(f"# {title}\n\n", encoding="utf-8")


def _ensure_trailing_newline(path: Path) -> None:
    """Make sure the file ends with a newline before appending."""
    if path.stat().st_size == 0:
        return
    with path.open("rb") as f:
        f.seek(-1, os.SEEK_END)
        if f.read(1) != b"\n":
            with path.open("a", encoding="utf-8") as out:
                out.write("\n")


def append_note(
    topic: str,
    content: str,
    date_str: Optional[str] = None,
    data_dir: Optional[Path] = None,
) -> Path:
    """Append a dated note to a topic file, creating the file if needed.

    Args:
        topic: The topic name (e.g. "churn", "Métricas", "to dos").
               An empty topic is saved to "inbox".
        content: The note text. Multi-line content is indented under the bullet.
        date_str: Optional date override in YYYY-MM-DD format. Defaults to today.
        data_dir: Optional data directory override (useful for tests).

    Returns:
        The path to the topic file.
    """
    content = content.strip()
    if not content:
        raise ValueError("content must not be empty")

    note_date = date_str or date.today().isoformat()
    path = get_topic_path(topic, data_dir)
    _create_topic_file(path, topic)
    _ensure_trailing_newline(path)

    lines = content.splitlines()
    entry = f"- {note_date} — {lines[0]}\n"
    for extra in lines[1:]:
        entry += f"  {extra}\n"

    with path.open("a", encoding="utf-8") as f:
        f.write(entry)

    return path


def list_topics(data_dir: Optional[Path] = None) -> list[str]:
    """Return the sorted topic slugs that have a Markdown file.

    README.md is ignored.
    """
    data_dir = data_dir or get_data_dir()
    if not data_dir.exists():
        return []
    return sorted(
        path.stem
        for path in data_dir.glob("*.md")
        if path.is_file() and path.stem.lower() != "readme"
    )


def read_topic(topic: str, data_dir: Optional[Path] = None) -> str:
    """Return the full Markdown content of a topic file.

    Args:
        topic: The topic name (e.g. "filmes", "churn").
        data_dir: Optional data directory override.

    Returns:
        The file content as a string.

    Raises:
        FileNotFoundError: If the topic file does not exist.
    """
    path = get_topic_path(topic, data_dir)
    if not path.is_file():
        raise FileNotFoundError(f"Topic '{topic}' does not exist.")
    return path.read_text(encoding="utf-8")


def search_notes(
    query: str,
    data_dir: Optional[Path] = None,
    limit: int = 20,
) -> list[dict[str, str]]:
    """Search notes across all topic files for a query string.

    Args:
        query: Case-insensitive substring to search for.
        data_dir: Optional data directory override.
        limit: Maximum number of matching lines to return.

    Returns:
        A list of dicts with keys: "topic", "line", "context_before", "context_after".
    """
    data_dir = data_dir or get_data_dir()
    if not data_dir.exists():
        return []

    query_lower = query.lower()
    matches: list[dict[str, str]] = []

    for path in data_dir.glob("*.md"):
        if not path.is_file() or path.stem.lower() == "readme":
            continue
        topic = path.stem
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if query_lower in line.lower():
                before = lines[i - 1] if i > 0 else ""
                after = lines[i + 1] if i + 1 < len(lines) else ""
                matches.append(
                    {
                        "topic": topic,
                        "line": line,
                        "context_before": before,
                        "context_after": after,
                    }
                )
                if len(matches) >= limit:
                    return matches
    return matches
