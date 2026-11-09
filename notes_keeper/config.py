"""Configuration for the notes-keeper clients.

Values come from environment variables, optionally loaded from a local ``.env``
file at the repository root. Existing environment variables always win.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = REPO_ROOT / ".env"


def load_env(path: Path | None = None) -> None:
    """Load simple ``KEY=VALUE`` pairs from a ``.env`` file into ``os.environ``."""
    env_path = path or DEFAULT_ENV_FILE
    if not env_path.is_file():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(key, value)


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    return int(raw) if raw else default


def _env_float(name: str, default: float) -> float:
    raw = _env(name)
    return float(raw) if raw else default


def _parse_user_ids(raw: str) -> frozenset[int]:
    ids: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if part:
            ids.add(int(part))
    return frozenset(ids)


@dataclass(frozen=True)
class Settings:
    base_url: str
    api_key: str
    model: str
    notes_dir: Path
    max_rounds: int
    history_limit: int
    llm_timeout: float
    llm_max_retries: int
    rate_limit_per_minute: int
    telegram_token: str
    allowed_user_ids: frozenset[int]

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> "Settings":
        load_env(env_file)

        base_url = _env("LLM_BASE_URL", "https://openrouter.ai/api/v1")
        api_key = _env("LLM_API_KEY")
        if not api_key and "localhost" not in base_url and "127.0.0.1" not in base_url:
            raise RuntimeError(
                "LLM_API_KEY is not set. Add it to .env (see .env.example)."
            )

        return cls(
            base_url=base_url,
            api_key=api_key or "local",
            model=_env("LLM_MODEL", "deepseek/deepseek-v4.1-flash"),
            notes_dir=Path(
                _env("NOTES_KEEPER_DIR", "~/notes/notes-keeper")
            ).expanduser().resolve(),
            max_rounds=_env_int("LLM_MAX_ROUNDS", 4),
            history_limit=_env_int("CHAT_HISTORY_LIMIT", 8),
            llm_timeout=_env_float("LLM_TIMEOUT_SECONDS", 30.0),
            llm_max_retries=_env_int("LLM_MAX_RETRIES", 2),
            rate_limit_per_minute=_env_int("RATE_LIMIT_PER_MINUTE", 20),
            telegram_token=_env("TELEGRAM_BOT_TOKEN"),
            allowed_user_ids=_parse_user_ids(_env("TELEGRAM_ALLOWED_USER_IDS")),
        )
