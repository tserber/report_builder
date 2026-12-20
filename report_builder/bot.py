"""Telegram-бот (python-telegram-bot): пересилає файли й запитання на FastAPI.

Лишається з плану ("Не переписувати з нуля... Telegram-бот лишається").
На відміну від старого bot.py, цей НЕ знає нічого про RAG/моделі напряму —
тільки HTTP-виклики до report_builder.api.app (Правило "єдина точка входу").
"""
from __future__ import annotations

from telegram import Update
from telegram.ext import Application, ContextTypes, MessageHandler, filters

from report_builder.core.config import get_settings

# TODO: винести в Settings (core/config.py), коли API не буде завжди localhost
# (напр. окремий контейнер у docker-compose з іншим hostname).
_API_BASE_URL = "http://localhost:8000"


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Пересилає завантажений файл у POST /cases/{case_label}/documents."""
    raise NotImplementedError(
        "Завантаження файлу з Telegram у FastAPI /cases/{case_label}/documents "
        "ще не реалізоване (потрібен вибір/створення справи в чаті)."
    )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Пересилає текстовий запит у POST /cases/{case_id}/query."""
    raise NotImplementedError(
        "Пересилання текстового запиту в FastAPI /cases/{case_id}/query ще не "
        "реалізоване (потрібне зіставлення Telegram-чату з case_id)."
    )


def build_application() -> Application:
    settings = get_settings()
    telegram_token = settings.telegram_bot_token
    if not telegram_token:
        raise RuntimeError("REPORT_BUILDER_TELEGRAM_BOT_TOKEN не задано в середовищі.")

    application = Application.builder().token(telegram_token).build()
    application.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    return application


def main() -> None:  # pragma: no cover - точка входу процесу бота
    application = build_application()
    application.run_polling()


if __name__ == "__main__":  # pragma: no cover
    main()
