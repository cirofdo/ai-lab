"""Tests for the guardrails: LLM timeout/retry, tool-call dedupe, rate limit."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from notes_keeper.agent import LLMUnavailableError, NotesAgent
from notes_keeper.config import Settings
from notes_keeper.telegram_bot import RateLimiter


def make_settings(**overrides) -> Settings:
    values = {
        "base_url": "http://localhost:1234/v1",
        "api_key": "test",
        "model": "test/model",
        "notes_dir": Path("/tmp/notes"),
        "max_rounds": 3,
        "history_limit": 8,
        "llm_timeout": 0.05,
        "llm_max_retries": 1,
        "rate_limit_per_minute": 5,
        "telegram_token": "",
        "allowed_user_ids": frozenset(),
    }
    values.update(overrides)
    return Settings(**values)


def text_response(text: str):
    message = SimpleNamespace(content=text, tool_calls=None)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def tool_response(*calls):
    message = SimpleNamespace(
        content=None,
        tool_calls=list(calls),
        model_dump=lambda **_: {"role": "assistant"},
    )
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def tool_call(name: str, arguments: dict, call_id: str = "call-1"):
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=json.dumps(arguments)),
    )


class FakeCompletions:
    """Replays a scripted list of results: exceptions are raised, others returned."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = 0

    async def create(self, **_kwargs):
        self.calls += 1
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


class SlowFirstCompletions:
    """Times out on the first call, then answers immediately."""

    def __init__(self, response, delay: float = 0.2):
        self.response = response
        self.delay = delay
        self.calls = 0

    async def create(self, **_kwargs):
        self.calls += 1
        if self.calls == 1:
            await asyncio.sleep(self.delay)
        return self.response


class AlwaysSlowCompletions:
    def __init__(self, delay: float = 0.2):
        self.delay = delay
        self.calls = 0

    async def create(self, **_kwargs):
        self.calls += 1
        await asyncio.sleep(self.delay)


class FakeLLM:
    def __init__(self, completions):
        self.chat = SimpleNamespace(completions=completions)


class FakeMCP:
    def __init__(self):
        self.calls: list[tuple[str, dict]] = []

    async def call_tool(self, name: str, arguments: dict):
        self.calls.append((name, arguments))
        return SimpleNamespace(content=[SimpleNamespace(text="saved")], is_error=False)


def make_agent(completions, mcp=None, **settings_overrides) -> NotesAgent:
    agent = NotesAgent(make_settings(**settings_overrides))
    agent._llm = FakeLLM(completions)
    agent._mcp = mcp or FakeMCP()
    agent._tools = []
    return agent


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch):
    async def _no_sleep(_seconds):
        return None

    monkeypatch.setattr("notes_keeper.agent._backoff", _no_sleep)


def test_timeout_is_retried_then_succeeds():
    completions = SlowFirstCompletions(text_response("ok"))
    agent = make_agent(completions, llm_timeout=0.05, llm_max_retries=1)

    assert asyncio.run(agent.reply("hi")) == "ok"
    assert completions.calls == 2


def test_retry_budget_exhausted_raises():
    completions = AlwaysSlowCompletions()
    agent = make_agent(completions, llm_timeout=0.05, llm_max_retries=2)

    with pytest.raises(LLMUnavailableError):
        asyncio.run(agent.reply("hi"))

    assert completions.calls == 3


def test_non_retryable_error_is_not_retried():
    completions = FakeCompletions([ValueError("bad request")])
    agent = make_agent(completions, llm_max_retries=2)

    with pytest.raises(ValueError):
        asyncio.run(agent.reply("hi"))

    assert completions.calls == 1


def test_duplicate_tool_call_runs_once():
    mcp = FakeMCP()
    duplicate = tool_call("list_topics", {})
    completions = FakeCompletions(
        [tool_response(duplicate, duplicate), text_response("done")]
    )
    agent = make_agent(completions, mcp=mcp)

    assert asyncio.run(agent.reply("hi")) == "done"
    assert mcp.calls == [("list_topics", {})]


def test_duplicate_across_rounds_runs_once():
    mcp = FakeMCP()
    completions = FakeCompletions(
        [
            tool_response(tool_call("read_topic", {"topic": "filmes"}, "a")),
            tool_response(tool_call("read_topic", {"topic": "filmes"}, "b")),
            text_response("done"),
        ]
    )
    agent = make_agent(completions, mcp=mcp)

    assert asyncio.run(agent.reply("hi")) == "done"
    assert mcp.calls == [("read_topic", {"topic": "filmes"})]


def test_same_tool_with_different_arguments_runs_twice():
    mcp = FakeMCP()
    completions = FakeCompletions(
        [
            tool_response(
                tool_call("read_topic", {"topic": "filmes"}, "a"),
                tool_call("read_topic", {"topic": "inbox"}, "b"),
            ),
            text_response("done"),
        ]
    )
    agent = make_agent(completions, mcp=mcp)

    assert asyncio.run(agent.reply("hi")) == "done"
    assert mcp.calls == [
        ("read_topic", {"topic": "filmes"}),
        ("read_topic", {"topic": "inbox"}),
    ]


def test_rate_limiter_blocks_after_limit():
    limiter = RateLimiter(per_minute=3)

    assert [limiter.allow(1) for _ in range(3)] == [True, True, True]
    assert limiter.allow(1) is False


def test_rate_limiter_window_slides():
    limiter = RateLimiter(per_minute=2, window_seconds=60)

    assert limiter.allow(1, now=0) is True
    assert limiter.allow(1, now=30) is True
    assert limiter.allow(1, now=45) is False
    assert limiter.allow(1, now=61) is True


def test_rate_limiter_is_per_user():
    limiter = RateLimiter(per_minute=1)

    assert limiter.allow(1) is True
    assert limiter.allow(1) is False
    assert limiter.allow(2) is True
