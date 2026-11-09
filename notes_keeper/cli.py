"""Interactive CLI prototype for the notes-keeper agent.

Run with:

    uv run python -m notes_keeper.cli

Use ``--test`` to write notes to a scratch folder outside the Obsidian vault.
"""

from __future__ import annotations

import argparse
import asyncio
import os
from dataclasses import replace
from pathlib import Path

from notes_keeper.agent import Conversation, NotesAgent
from notes_keeper.config import Settings

DEFAULT_TEST_DIR = "~/notes-keeper-test"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="notes_keeper.cli",
        description="Chat with the notes-keeper agent.",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help=(
            "write notes to a scratch folder instead of the vault "
            f"(default: $NOTES_KEEPER_TEST_DIR or {DEFAULT_TEST_DIR})"
        ),
    )
    return parser.parse_args(argv)


def test_notes_dir() -> Path:
    """Return the scratch notes directory used by ``--test``."""
    return (
        Path(os.environ.get("NOTES_KEEPER_TEST_DIR", DEFAULT_TEST_DIR))
        .expanduser()
        .resolve()
    )


async def main(test: bool = False) -> None:
    settings = Settings.from_env()
    if test:
        settings = replace(settings, notes_dir=test_notes_dir())

    print(f"model: {settings.model}")
    print(f"notes: {settings.notes_dir}")
    if test:
        print("mode: test (the real vault is untouched)")
    print("Type a message, or 'exit' to quit.\n")

    conversation = Conversation(limit=settings.history_limit)

    async with NotesAgent(settings, verbose=True) as agent:
        while True:
            try:
                text = input("you> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break

            if not text:
                continue
            if text.lower() in {"exit", "quit", "sair"}:
                break

            answer = await agent.reply(text, conversation.messages)
            conversation.add_turn(text, answer)
            print(f"bot> {answer}\n")


if __name__ == "__main__":
    args = parse_args()
    asyncio.run(main(test=args.test))
