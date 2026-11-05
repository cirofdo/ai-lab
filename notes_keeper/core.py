"""Core logic for notes-keeper.

This module contains pure Python logic for saving notes, managing themes,
updating the index, and committing to git. No MCP, no LLM dependencies.
"""

from __future__ import annotations

import os
import re
import subprocess
from datetime import date
from pathlib import Path
from typing import Optional


# Default data directory relative to the repo root
DEFAULT_DATA_DIR = Path("notes-keeper-data")


def get_data_dir() -> Path:
    """Get the notes data directory from environment or default."""
    env_dir = os.environ.get("NOTES_KEEPER_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return DEFAULT_DATA_DIR.resolve()


def normalize_theme(theme: str) -> str:
    """Normalize a theme name to a filesystem-safe slug.

    Examples:
        "Churn Rate" -> "churn-rate"
        "API v2" -> "api-v2"
        "  spaces  " -> "spaces"
    """
    # Lowercase, replace non-alphanumeric with hyphen, collapse multiple hyphens
    slug = re.sub(r"[^a-z0-9]+", "-", theme.strip().lower())
    # Remove leading/trailing hyphens
    slug = slug.strip("-")
    return slug or "inbox"


def get_theme_dir(theme: str, data_dir: Optional[Path] = None) -> Path:
    """Get the directory path for a theme.

    If theme normalizes to empty or 'inbox', returns the inbox directory.
    """
    data_dir = data_dir or get_data_dir()
    slug = normalize_theme(theme)
    if slug == "inbox":
        return data_dir / "inbox"
    return data_dir / slug


def generate_filename(theme: str, note_type: str) -> str:
    """Generate a filename for a note.

    Format: YYYY-MM-DD-<theme-slug>-<type>.md
    """
    today = date.today().isoformat()
    slug = normalize_theme(theme)
    return f"{today}-{slug}-{note_type}.md"


def build_note_content(
    worked_content: str,
    raw_content: str,
    theme: str,
    note_type: str,
    tags: Optional[list[str]] = None,
) -> str:
    """Build the full markdown content for a note file.

    Structure:
    ---
    date: YYYY-MM-DD
    theme: <slug>
    type: <type>
    tags: [tag1, tag2]
    ---
    # Worked Content

    <worked_content>

    ---

    # Raw Content

    <raw_content>
    """
    today = date.today().isoformat()
    slug = normalize_theme(theme)

    # Frontmatter
    lines = [
        "---",
        f"date: {today}",
        f"theme: {slug}",
        f"type: {note_type}",
    ]
    if tags:
        tags_str = ", ".join(f'"{t}"' for t in tags)
        lines.append(f"tags: [{tags_str}]")
    lines.append("---")
    lines.append("")

    # Worked content section
    if worked_content.strip():
        lines.append("# Worked Content")
        lines.append("")
        lines.append(worked_content.strip())
        lines.append("")

    # Separator
    lines.append("---")
    lines.append("")

    # Raw content section (source of truth)
    lines.append("# Raw Content")
    lines.append("")
    lines.append(raw_content.strip())

    return "\n".join(lines)


def save_note(
    raw_content: str,
    theme: str,
    note_type: str = "discovery",
    tags: Optional[list[str]] = None,
    worked_content: str = "",
    data_dir: Optional[Path] = None,
) -> Path:
    """Save a note to the filesystem.

    Args:
        raw_content: The raw/original content (source of truth).
        theme: The theme/topic of the note (e.g., "churn", "architecture").
        note_type: Type of note: discovery, idea, conversation, decision.
        tags: Optional list of tags.
        worked_content: The processed/structured content (decisions, findings, etc.).
                        If empty, only raw content is saved.
        data_dir: Optional override for the data directory.

    Returns:
        Path to the saved note file.
    """
    data_dir = data_dir or get_data_dir()
    theme_dir = get_theme_dir(theme, data_dir)
    theme_dir.mkdir(parents=True, exist_ok=True)

    filename = generate_filename(theme, note_type)
    file_path = theme_dir / filename

    content = build_note_content(
        worked_content=worked_content,
        raw_content=raw_content,
        theme=theme,
        note_type=note_type,
        tags=tags,
    )

    file_path.write_text(content, encoding="utf-8")
    return file_path


def list_themes(data_dir: Optional[Path] = None) -> list[str]:
    """Return sorted list of theme slugs that have notes.

    Ignores: inbox/, .git/, INDICE.md, README.md, and any non-directory entries.
    """
    data_dir = data_dir or get_data_dir()
    if not data_dir.exists():
        return []

    ignore = {"inbox", ".git", "INDICE.md", "README.md"}
    themes = [
        entry.name
        for entry in data_dir.iterdir()
        if entry.is_dir() and entry.name not in ignore
    ]
    return sorted(themes)


def _parse_frontmatter(content: str) -> dict:
    """Parse YAML-like frontmatter from markdown content.

    Expects format:
    ---
    key: value
    ---
    """
    if not content.startswith("---"):
        return {}

    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}

    frontmatter_text = parts[1].strip()
    result = {}

    for line in frontmatter_text.split("\n"):
        line = line.strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()

        # Handle tags array: tags: ["tag1", "tag2"]
        if value.startswith("[") and value.endswith("]"):
            value = value[1:-1]
            value = [v.strip().strip('"') for v in value.split(",") if v.strip()]

        result[key] = value

    return result


def update_index(data_dir: Optional[Path] = None) -> Path:
    """Update INDICE.md with a table of all notes.

    Scans all theme directories, reads each note's frontmatter,
    and writes a markdown table to INDICE.md in the data directory.

    Returns:
        Path to the updated INDICE.md file.
    """
    data_dir = data_dir or get_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)

    index_path = data_dir / "INDICE.md"
    themes = list_themes(data_dir)

    rows = []

    for theme in themes:
        theme_dir = data_dir / theme
        if not theme_dir.exists():
            continue

        for note_file in sorted(theme_dir.glob("*.md")):
            content = note_file.read_text(encoding="utf-8")
            meta = _parse_frontmatter(content)

            note_date = meta.get("date", "")
            note_theme = meta.get("theme", theme)
            note_type = meta.get("type", "")
            tags = meta.get("tags", [])
            tags_str = ", ".join(tags) if isinstance(tags, list) else str(tags)

            # Relative path from data_dir
            rel_path = note_file.relative_to(data_dir)

            rows.append({
                "date": note_date,
                "theme": note_theme,
                "type": note_type,
                "path": str(rel_path),
                "tags": tags_str,
            })

    # Sort by date descending (newest first)
    rows.sort(key=lambda r: r["date"], reverse=True)

    # Build markdown table
    lines = [
        "# Índice de Notas",
        "",
        "| Data | Tema | Tipo | Arquivo | Tags |",
        "|------|------|------|---------|------|",
    ]

    for row in rows:
        file_link = f"[{row['path']}]({row['path']})"
        lines.append(f"| {row['date']} | {row['theme']} | {row['type']} | {file_link} | {row['tags']} |")

    if not rows:
        lines.append("| | | | *Nenhuma nota encontrada* | |")

    index_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return index_path


def commit(
    note_path: Path,
    data_dir: Optional[Path] = None,
    message: Optional[str] = None,
) -> str:
    """Git commit the note file and updated index.

    Args:
        note_path: Path to the note file that was added/updated.
        data_dir: Optional override for the data directory.
        message: Optional custom commit message. If not provided,
                 generates standard message: "notes: add <relative-path>"

    Returns:
        The commit hash (short).

    Note:
        Does NOT push. Push is manual per the plan.
    """
    data_dir = data_dir or get_data_dir()
    index_path = data_dir / "INDICE.md"

    # Ensure index is up to date before commit
    update_index(data_dir)

    # Get relative paths from data_dir
    try:
        note_rel = note_path.relative_to(data_dir)
    except ValueError:
        # note_path might not be under data_dir
        note_rel = note_path

    index_rel = index_path.relative_to(data_dir)

    # Default commit message
    if message is None:
        message = f"notes: add {note_rel}"

    # Run git commands
    def run_git(*args: str) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=data_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
        return result.stdout.strip()

    # Add files
    run_git("add", str(note_rel), str(index_rel))

    # Commit
    run_git("commit", "-m", message)

    # Get short hash
    commit_hash = run_git("rev-parse", "--short", "HEAD")
    return commit_hash