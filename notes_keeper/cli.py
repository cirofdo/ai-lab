"""Interactive CLI prototype for the notes-keeper agent.

Run with:

    uv run python -m notes_keeper.cli
"""

from __future__ import annotations

import asyncio

from notes_keeper.agent import Conversation, NotesAgent
from notes_keeper.config import Settings


async def main() -> None:
    settings = Settings.from_env()

    print(f"model: {settings.model}")
    print(f"notes: {settings.notes_dir}")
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
    asyncio.run(main())
