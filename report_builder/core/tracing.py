"""Наскрізне спостереження (Langfuse self-hosted, сервіс `langfuse` у
docker-compose.yml).

Обгортає виклики моделей/зовнішніх сервісів, не змінюючи бізнес-контракт
функції. На відміну від попередньої версії (чистий no-op логер), тут уже є
реальна спроба підключення Langfuse SDK — але БЕЗ запуску й перевірки: якщо
клієнт Langfuse не вдається створити (немає ключів, пакет не встановлений,
сервіс недоступний), модуль мовчки падає назад на логування, щоб жоден інший
модуль ніколи не впав через відсутність спостереження.

УВАГА: точні назви методів Langfuse SDK (`start_span`, `trace(...)`,
`span.end(level=...)`) НЕ перевірені запуском і можуть не збігатися з
реальною версією пакета `langfuse` з requirements.txt — звірити з
документацією встановленої версії перед першим реальним використанням.
"""
from __future__ import annotations

import functools
import logging
import time
from typing import Any, Callable, ParamSpec, TypeVar

from report_builder.core.config import get_settings

logger = logging.getLogger("report_builder.tracing")

P = ParamSpec("P")
R = TypeVar("R")

_langfuse_client: Any = None
_langfuse_init_attempted = False


def _get_langfuse_client() -> Any:
    """Лінькі ініціалізує Langfuse-клієнт один раз на процес.

    Повертає None, якщо пакет `langfuse` не встановлений або ключі не задані
    — виклики `traced`/`CaseTrace` тоді деградують до самого логування.
    """
    global _langfuse_client, _langfuse_init_attempted
    if _langfuse_init_attempted:
        return _langfuse_client

    _langfuse_init_attempted = True
    settings = get_settings()
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        logger.info("langfuse_disabled", extra={"reason": "no keys configured"})
        return None

    try:
        from langfuse import Langfuse  # type: ignore[import-not-found]

        _langfuse_client = Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
    except Exception:  # noqa: BLE001 - спостереження не має валити основний потік
        logger.exception("langfuse_init_failed")
        _langfuse_client = None

    return _langfuse_client


def traced(step_name: str) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Декоратор для кроків, що варто трасувати (виклики LLM, скрапінг, OCR)."""

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            client = _get_langfuse_client()
            span = None
            if client is not None:
                try:
                    span = client.start_span(name=step_name)
                except Exception:  # noqa: BLE001
                    logger.exception("langfuse_span_start_failed", extra={"step": step_name})
                    span = None

            started_at = time.monotonic()
            logger.info("step_start", extra={"step": step_name})
            try:
                result = func(*args, **kwargs)
            except Exception:
                logger.exception("step_failed", extra={"step": step_name})
                if span is not None:
                    _safe_end_span(span, level="ERROR")
                raise
            else:
                duration_ms = (time.monotonic() - started_at) * 1000
                logger.info(
                    "step_done",
                    extra={"step": step_name, "duration_ms": duration_ms},
                )
                if span is not None:
                    _safe_end_span(span, level="DEFAULT")
                return result

        return wrapper

    return decorator


def _safe_end_span(span: Any, level: str) -> None:
    try:
        span.end(level=level)
    except Exception:  # noqa: BLE001
        logger.exception("langfuse_span_end_failed")


class CaseTrace:
    """Контекст трасування для однієї справи — групує кроки в один трейс у Langfuse."""

    def __init__(self, case_id: str) -> None:
        self.case_id = case_id
        self._trace: Any = None

    def __enter__(self) -> "CaseTrace":
        logger.info("trace_start", extra={"case_id": self.case_id})
        client = _get_langfuse_client()
        if client is not None:
            try:
                self._trace = client.trace(name="case", metadata={"case_id": self.case_id})
            except Exception:  # noqa: BLE001
                logger.exception("langfuse_trace_start_failed", extra={"case_id": self.case_id})
                self._trace = None
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        logger.info("trace_end", extra={"case_id": self.case_id, "error": exc is not None})
        if self._trace is not None:
            try:
                self._trace.update(output={"error": exc is not None})
            except Exception:  # noqa: BLE001
                logger.exception("langfuse_trace_end_failed", extra={"case_id": self.case_id})
