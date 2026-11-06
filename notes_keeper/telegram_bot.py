"""Telegram front-end for the notes-keeper agent.

Run with:

    uv run python -m notes_keeper.telegram_bot

The bot only answers users listed in ``TELEGRAM_ALLOWED_USER_IDS``. Send
``/id`` to the bot to discover your numeric Telegram ID.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from notes_keeper.agent import Conversation, NotesAgent
from notes_keeper.config import Settings

logger = logging.getLogger(__name__)

MAX_INPUT_CHARS = 2000
MAX_TELEGRAM_CHARS = 4000

HELP_TEXT = (
    "Oi! Eu anoto coisas em arquivos Markdown.\n\n"
    "Fale normalmente, por exemplo:\n"
    '"anota que preciso falar com o Kevin sobre o churn"\n\n'
    "Comandos:\n"
    "/temas — lista os temas existentes\n"
    "/limpar — esquece o contexto desta conversa\n"
    "/id — mostra seu ID do Telegram\n"
    "/ajuda — mostra esta mensagem"
)


@dataclass
class BotState:
    agent: NotesAgent
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    chats: dict[int, Conversation] = field(default_factory=dict)


def _settings(context: ContextTypes.DEFAULT_TYPE) -> Settings:
    return context.application.bot_data["settings"]


def _state(context: ContextTypes.DEFAULT_TYPE) -> BotState:
    return context.application.bot_data["state"]


def _is_allowed(user_id: int, allowed: frozenset[int]) -> bool:
    return user_id in allowed


def _split_message(text: str, limit: int = MAX_TELEGRAM_CHARS) -> list[str]:
    if len(text) <= limit:
        return [text]
    return [text[i : i + limit] for i in range(0, len(text), limit)]


def _message_text(message) -> str:
    text = (message.text or "").strip()
    replied = message.reply_to_message
    if replied is not None and replied.text:
        return f"[Mensagem respondida]\n{replied.text.strip()}\n\n[Pedido]\n{text}"
    return text


async def _send_long(message, text: str) -> None:
    for chunk in _split_message(text):
        await message.reply_text(chunk)


async def _deny(message, user_id: int) -> None:
    await message.reply_text(
        "Não autorizado.\n"
        f"Seu ID é {user_id}. Envie /id para confirmar."
    )


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return
    if not _is_allowed(user.id, _settings(context).allowed_user_ids):
        await _deny(message, user.id)
        return
    await message.reply_text(HELP_TEXT)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return
    if not _is_allowed(user.id, _settings(context).allowed_user_ids):
        await _deny(message, user.id)
        return
    await message.reply_text(HELP_TEXT)


async def cmd_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return
    await message.reply_text(f"Seu ID do Telegram é {user.id}.")


async def cmd_topics(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return
    if not _is_allowed(user.id, _settings(context).allowed_user_ids):
        await _deny(message, user.id)
        return

    state = _state(context)
    try:
        async with state.lock:
            topics = await state.agent.list_topics()
    except Exception:
        logger.exception("failed to list topics")
        await message.reply_text("Não consegui listar os temas.")
        return

    if topics:
        await message.reply_text("Temas:\n" + "\n".join(f"- {topic}" for topic in topics))
    else:
        await message.reply_text("Nenhum tema ainda.")


async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return
    if not _is_allowed(user.id, _settings(context).allowed_user_ids):
        await _deny(message, user.id)
        return

    _state(context).chats.pop(message.chat_id, None)
    await message.reply_text("Contexto da conversa apagado.")


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return

    settings = _settings(context)
    if not _is_allowed(user.id, settings.allowed_user_ids):
        await _deny(message, user.id)
        return

    text = _message_text(message)
    if not text:
        return
    if len(text) > MAX_INPUT_CHARS:
        await message.reply_text(
            f"Mensagem muito longa. O limite é {MAX_INPUT_CHARS} caracteres."
        )
        return

    state = _state(context)
    conversation = state.chats.setdefault(
        message.chat_id, Conversation(limit=settings.history_limit)
    )

    await context.bot.send_chat_action(
        chat_id=message.chat_id, action=ChatAction.TYPING
    )

    try:
        async with state.lock:
            answer = await state.agent.reply(text, conversation.messages)
    except Exception:
        logger.exception("failed to answer message")
        await message.reply_text("Deu erro ao processar a mensagem. Tente de novo.")
        return

    conversation.add_turn(text, answer)
    await _send_long(message, answer or "Não entendi.")


async def _post_init(app: Application) -> None:
    settings: Settings = app.bot_data["settings"]
    app.bot_data["state"] = BotState(agent=await NotesAgent(settings).start())

    if not settings.allowed_user_ids:
        logger.warning(
            "TELEGRAM_ALLOWED_USER_IDS is empty: every message will be denied. "
            "Send /id to the bot and add the number to .env."
        )


async def _post_shutdown(app: Application) -> None:
    state: BotState | None = app.bot_data.get("state")
    if state is not None:
        await state.agent.stop()


def main() -> None:
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        level=logging.INFO,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    settings = Settings.from_env()
    if not settings.telegram_token:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN is not set. Create a bot with @BotFather "
            "and add the token to .env (see .env.example)."
        )

    app = (
        Application.builder()
        .token(settings.telegram_token)
        .post_init(_post_init)
        .post_shutdown(_post_shutdown)
        .build()
    )
    app.bot_data["settings"] = settings

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("ajuda", cmd_help))
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(CommandHandler("temas", cmd_topics))
    app.add_handler(CommandHandler("limpar", cmd_clear))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))

    logger.info(
        "starting bot; allowed users: %s",
        ", ".join(str(i) for i in sorted(settings.allowed_user_ids)) or "none",
    )
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
