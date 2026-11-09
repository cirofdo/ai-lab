"""A small tool-calling agent that talks to the notes-keeper MCP server.

The agent is provider-agnostic: any OpenAI-compatible endpoint works
(OpenRouter, DeepSeek, Ollama, ...). The MCP server is launched as a
subprocess, so the agent and the tools stay separate processes.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from typing import Any

from mcp import Client
from mcp.client.stdio import StdioServerParameters
from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
    RateLimitError,
)

from notes_keeper.config import REPO_ROOT, Settings

logger = logging.getLogger(__name__)


class LLMUnavailableError(RuntimeError):
    """Raised when the LLM stays unreachable after the retry budget."""


async def _backoff(seconds: float) -> None:
    """Sleep between retries. Kept separate so tests can skip the wait."""
    await asyncio.sleep(seconds)


SYSTEM_PROMPT = """\
You are the notes-keeper assistant. You talk to the user over a chat and you
can save, read, and search notes in local Markdown files through the
notes-keeper tools.

Tools:
- `append_note(topic, content)` — save a new note (only when the user asks).
- `list_topics()` — list existing topic names.
- `read_topic(topic)` — read the full content of a topic file.
- `search_notes(query, limit)` — search all topics for a text fragment.

Rules for saving:
- Save a note only when the user explicitly asks ("save this", "note this",
  "anota isso", "lembra disso"). Never save on your own.
- Always call `list_topics` first to see what topics already exist.
- Pick a short topic name. Reuse an existing topic instead of creating a
  near-duplicate (e.g. use `filmes` not `movies`).
- If the user mentions a clear category (e.g. "filmes", "livros", "tarefas",
  "ideias", "receitas") and no existing topic fits, use that category as the
  topic — the tool will create the file.
- If the user did not name a topic and no existing topic fits, pass an empty
  topic so the note goes to `inbox`. Do not ask just because the topic is
  missing; ask only when the user named a topic that could mean two different
  files.
- A topic is a category to look up later, not a word from the note. For a
  one-off item, prefer `inbox` or an existing broad topic over a new file
  named after the item.
- Write the note in the user's language and keep the useful context from the
  conversation, but stay concise. Do not invent facts, names, dates, or
  commitments.
- Write only the fact to remember, not the instruction. If the user says
  "anota que X, é do churn", save "X"; the topic already lives in the file
  name.
- The tool adds the date. Do not put the date in the content.
- After saving, confirm in one short sentence and mention the topic file.
- The tool only appends. Never claim to edit or delete old notes.

Rules for reading:
- When the user asks "what do I have in X?" or "show me X", call `read_topic`.
- When the user asks "find Y" or "search for Y", call `search_notes`.
- Do not guess the content of a file — always use the tools.

You can also chat normally when the user is not asking for a note.

Always reply in the user's language. If that language is Portuguese, use
Brazilian Portuguese.
"""


@dataclass
class Conversation:
    """Short in-memory chat history: plain user/assistant text turns.

    Tool calls are not stored. Each turn rebuilds its own tool loop, and the
    history only needs the conversational context.
    """

    limit: int = 8
    messages: list[dict[str, str]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.limit = max(2, self.limit - self.limit % 2)

    def add_turn(self, user: str, assistant: str) -> None:
        self.messages.extend(
            [
                {"role": "user", "content": user},
                {"role": "assistant", "content": assistant},
            ]
        )
        if len(self.messages) > self.limit:
            self.messages = self.messages[-self.limit :]


def _to_openai_tools(tools: list[Any]) -> list[dict[str, Any]]:
    """Convert MCP tool definitions to the OpenAI tool schema."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema,
            },
        }
        for tool in tools
    ]


def _tool_output(result: Any) -> str:
    """Flatten an MCP tool result into text for the LLM."""
    parts: list[str] = []
    for block in result.content:
        text = getattr(block, "text", None)
        parts.append(text if text is not None else str(block))
    output = "\n".join(parts).strip() or "(no output)"
    return f"ERROR: {output}" if result.is_error else output


class NotesAgent:
    """An MCP host plus an LLM loop.

    Use it as an async context manager:

        async with NotesAgent(settings) as agent:
            answer = await agent.reply("anota que ...")
    """

    def __init__(self, settings: Settings, verbose: bool = False) -> None:
        self.settings = settings
        self.verbose = verbose
        self._stack = AsyncExitStack()
        self._mcp: Client | None = None
        self._llm: AsyncOpenAI | None = None
        self._tools: list[dict[str, Any]] = []

    async def __aenter__(self) -> NotesAgent:
        return await self.start()

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.stop(exc_type, exc, tb)

    async def start(self) -> NotesAgent:
        """Connect to the MCP server and prepare the LLM client."""
        await self._stack.__aenter__()

        try:
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "notes_keeper.mcp_server"],
                env={"NOTES_KEEPER_DIR": str(self.settings.notes_dir)},
                cwd=str(REPO_ROOT),
            )
            self._mcp = await self._stack.enter_async_context(Client(params))

            listing = await self._mcp.list_tools()
            self._tools = _to_openai_tools(listing.tools)

            self._llm = AsyncOpenAI(
                base_url=self.settings.base_url,
                api_key=self.settings.api_key,
                # The agent owns the retry policy; do not stack SDK retries on top.
                max_retries=0,
            )
        except BaseException:
            await self._stack.__aexit__(*sys.exc_info())
            raise

        return self

    async def stop(self, exc_type: Any = None, exc: Any = None, tb: Any = None) -> None:
        """Close the LLM client and the MCP subprocess."""
        if self._llm is not None:
            await self._llm.close()
            self._llm = None
        await self._stack.__aexit__(exc_type, exc, tb)

    async def list_topics(self) -> list[str]:
        """Ask the MCP server for the existing topics, without the LLM."""
        if self._mcp is None:
            raise RuntimeError("NotesAgent must be started before listing topics")

        result = await self._mcp.call_tool("list_topics", {})
        if result.is_error:
            raise RuntimeError(_tool_output(result))

        structured = result.structured_content or {}
        topics = structured.get("result")
        if isinstance(topics, list):
            return [str(topic) for topic in topics]

        return [
            line.strip() for line in _tool_output(result).splitlines() if line.strip()
        ]

    async def _chat_completion(self, messages: list[dict[str, Any]]) -> Any:
        """Call the LLM with a timeout and a small retry budget.

        Only transient failures are retried (timeouts, connection drops, rate
        limits, provider 5xx). Authentication and bad-request errors are
        raised immediately: retrying them just wastes time.
        """
        if self._llm is None:
            raise RuntimeError("NotesAgent must be started before calling the LLM")

        attempts = max(0, self.settings.llm_max_retries) + 1
        last_error: BaseException | None = None

        for attempt in range(1, attempts + 1):
            try:
                return await asyncio.wait_for(
                    self._llm.chat.completions.create(
                        model=self.settings.model,
                        messages=messages,
                        tools=self._tools,
                        tool_choice="auto",
                    ),
                    timeout=self.settings.llm_timeout,
                )
            except (
                TimeoutError,
                APITimeoutError,
                APIConnectionError,
                RateLimitError,
                InternalServerError,
            ) as exc:
                last_error = exc
                logger.warning(
                    "llm call failed (attempt %d/%d): %s", attempt, attempts, exc
                )
                if attempt < attempts:
                    await _backoff(2 ** (attempt - 1))

        raise LLMUnavailableError(
            "The model provider is unavailable right now. Try again in a minute."
        ) from last_error

    async def reply(
        self, text: str, history: list[dict[str, str]] | None = None
    ) -> str:
        """Answer one user message, running the tool loop as needed."""
        if self._llm is None or self._mcp is None:
            raise RuntimeError("NotesAgent must be used as an async context manager")

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            *(history or []),
            {"role": "user", "content": text},
        ]
        seen_calls: set[tuple[str, str]] = set()

        for _ in range(self.settings.max_rounds):
            response = await self._chat_completion(messages)
            message = response.choices[0].message

            if not message.tool_calls:
                return (message.content or "").strip()

            messages.append(message.model_dump(exclude_none=True))

            for call in message.tool_calls:
                name = call.function.name
                try:
                    arguments = json.loads(call.function.arguments or "{}")
                except json.JSONDecodeError:
                    output = "ERROR: the tool arguments are not valid JSON."
                else:
                    key = (name, json.dumps(arguments, sort_keys=True, default=str))
                    if key in seen_calls:
                        output = "SKIPPED: duplicate tool call in the same turn."
                    else:
                        seen_calls.add(key)
                        if self.verbose:
                            print(f"[tool] {name}({arguments})", file=sys.stderr)
                        result = await self._mcp.call_tool(name, arguments)
                        output = _tool_output(result)
                        logger.info("tool=%s ok=%s", name, not result.is_error)

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": output,
                    }
                )

        return "Não consegui concluir: limite de rodadas atingido."
