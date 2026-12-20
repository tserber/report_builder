"""Єдина точка конфігурації. Жоден модуль не читає env напряму — тільки звідси."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="REPORT_BUILDER_", extra="ignore")

    # Приймання / файли
    storage_root: Path = Path("./data/cases")

    # FastAPI — єдина точка входу, яку викликають bot.py і ui/streamlit_app.py
    api_base_url: str = "http://localhost:8000"

    # Postgres (джерело правди)
    postgres_dsn: str = "postgresql+psycopg://report_builder:report_builder@localhost:5432/report_builder"

    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "report_builder_chunks"

    # Черга
    broker_url: str = "amqp://guest:guest@localhost:5672//"

    # Моделі — локальні (Ollama)
    ollama_base_url: str = "http://localhost:11434"
    classification_model: str = "qwen3:1.7b"
    anonymization_controller_model: str = "qwen3:1.7b"

    # Моделі — хмара (використовуються лише над знеособленим текстом)
    cloud_provider: str = "groq"  # groq | anthropic | openai
    cloud_api_key: str = Field(default="", repr=False)
    cloud_extraction_model: str = "llama-3.3-70b-versatile"
    cloud_report_text_model: str = "llama-3.3-70b-versatile"

    # Спостереження
    langfuse_host: str = "http://localhost:3000"
    langfuse_public_key: str = Field(default="", repr=False)
    langfuse_secret_key: str = Field(default="", repr=False)
    sentry_dsn: str = ""

    # Telegram-бот
    telegram_bot_token: str = Field(default="", repr=False)

    # Порогові значення (Правило 2, Правило 6)
    classification_confidence_threshold: float = 0.7
    min_analogs_required: int = 3
    analog_price_spread_warning_ratio: float = 0.35


@lru_cache
def get_settings() -> Settings:
    return Settings()
