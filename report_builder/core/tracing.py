"""Наскрізне спостереження (Langfuse self-hosted).

Обгортає виклики моделей/зовнішніх сервісів, не змінюючи бізнес-контракт
функції. Реалізація інтеграції з Langfuse SDK — точка розширення; зараз
декоратор працює як no-op логер, щоб решта коду могла залежати від
стабільного інтерфейсу вже зараз.
"""
from __future__ import annotations

import functools
import logging
import time
from typing import Any, Callable, ParamSpec, TypeVar

logger = logging.getLogger("report_builder.tracing")

P = ParamSpec("P")
R = TypeVar("R")


def traced(step_name: str) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Декоратор для кроків, що варто трасувати (виклики LLM, скрапінг, OCR)."""

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            started_at = time.monotonic()
            logger.info("step_start", extra={"step": step_name})
            try:
                result = func(*args, **kwargs)
            except Exception:
                logger.exception("step_failed", extra={"step": step_name})
                raise
            else:
                duration_ms = (time.monotonic() - started_at) * 1000
                logger.info(
                    "step_done",
                    extra={"step": step_name, "duration_ms": duration_ms},
                )
                return result

        return wrapper

    return decorator


class CaseTrace:
    """Контекст трасування для однієї справи — групує кроки в один трейс у Langfuse."""

    def __init__(self, case_id: str) -> None:
        self.case_id = case_id

    def __enter__(self) -> "CaseTrace":
        logger.info("trace_start", extra={"case_id": self.case_id})
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        logger.info("trace_end", extra={"case_id": self.case_id, "error": exc is not None})
