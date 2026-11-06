"""MCP adapter for notes-keeper.

Exposes the notes-keeper core as MCP tools. Thin wrappers only: no business
logic here.
"""

from __future__ import annotations

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from notes_keeper.core import append_note as _append_note
from notes_keeper.core import list_topics as _list_topics
from notes_keeper.core import read_topic as _read_topic
from notes_keeper.core import search_notes as _search_notes

mcp = MCPServer("notes-keeper")


@mcp.tool()
def append_note(topic: str, content: str) -> str:
    """Append a note to a topic file, creating the file if needed.

    Use this when the user asks to save a note, idea, to-do, discovery,
    movie, recipe, or any other quick note.

    Args:
        topic: Short topic name, e.g. "churn", "to-dos", "movies".
            Pass an empty string when the topic is unclear; the note goes to "inbox".
        content: The note text. Keep it concise and in the user's language.

    Returns:
        The path to the topic file.
    """
    try:
        path = _append_note(topic=topic, content=content)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return str(path)


@mcp.tool()
def list_topics() -> list[str]:
    """List the existing note topics.

    Use this to reuse an existing topic instead of creating a near-duplicate.
    """
    return _list_topics()


@mcp.tool()
def read_topic(topic: str) -> str:
    """Read the full content of a topic file.

    Use this when the user asks what notes exist for a specific topic.

    Args:
        topic: The topic name, e.g. "filmes", "churn".

    Returns:
        The Markdown content of the topic file.
    """
    try:
        return _read_topic(topic=topic)
    except FileNotFoundError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool()
def search_notes(query: str, limit: int = 20) -> list[dict[str, str]]:
    """Search notes across all topics for a text fragment.

    Use this when the user wants to find something but does not know the topic.

    Args:
        query: Text to search for (case-insensitive).
        limit: Maximum number of matches to return (default 20).

    Returns:
        A list of matches, each with: topic, line, context_before, context_after.
    """
    return _search_notes(query=query, limit=limit)


if __name__ == "__main__":
    mcp.run()
