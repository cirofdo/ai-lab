import os
from pathlib import Path

from notes_keeper.config import Settings


def test_settings_load_env_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "LLM_API_KEY=secret\n"
        "LLM_MODEL=test/model\n"
        "NOTES_KEEPER_DIR=~/somewhere\n",
        encoding="utf-8",
    )

    keys = ("LLM_API_KEY", "LLM_MODEL", "NOTES_KEEPER_DIR")
    saved = {key: os.environ.get(key) for key in keys}
    try:
        settings = Settings.from_env(env_file)

        assert settings.api_key == "secret"
        assert settings.model == "test/model"
        assert settings.notes_dir == Path("~/somewhere").expanduser().resolve()
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
