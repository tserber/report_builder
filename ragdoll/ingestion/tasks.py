"""Celery-таски обробки документів (чергa, Етап 1/докер-сервіс `worker`).

Точка підключення для `IngestionService._enqueue_processing`. Не містить
реальної Celery-конфігурації (broker/backend) — лише контракт задачі.
"""
from __future__ import annotations

from celery import Celery

from ragdoll.core.config import get_settings

_settings = get_settings()
celery_app = Celery("ragdoll", broker=_settings.broker_url)


@celery_app.task(name="ragdoll.process_document")
def process_document_task(document_id: str) -> None:
    """Повний пайплайн обробки одного документа: parsing -> classification ->
    grouping -> (за потреби) anonymization -> extraction.

    Точка розширення: оркеструє виклики ragdoll.parsing/classification/
    grouping/anonymization/extraction і пише результати через
    ragdoll.storage.repository. Зараз лише контракт задачі для Celery.
    """
    raise NotImplementedError(
        f"Обробка document_id={document_id} у черзі ще не реалізована."
    )
