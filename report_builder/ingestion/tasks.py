"""Celery-таски обробки документів (чергa, Етап 1/докер-сервіс `worker`).

Точка підключення для `IngestionService._enqueue_processing`. Не містить
реальної Celery-конфігурації (broker/backend) — лише контракт задачі.
"""
from __future__ import annotations

from celery import Celery

from report_builder.core.config import get_settings

_settings = get_settings()
celery_app = Celery("report_builder", broker=_settings.broker_url)


@celery_app.task(name="report_builder.process_document")
def process_document_task(document_id: str) -> None:
    """Повний пайплайн обробки одного документа: parsing -> classification ->
    grouping -> (за потреби) anonymization -> extraction.

    Точка розширення: оркеструє виклики report_builder.parsing/classification/
    grouping/anonymization/extraction і пише результати через
    report_builder.storage.repository. Зараз лише контракт задачі для Celery.
    """
    raise NotImplementedError(
        f"Обробка document_id={document_id} у черзі ще не реалізована."
    )
