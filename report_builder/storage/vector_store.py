"""Клієнт Qdrant — шматки документів і аналоги з полями в payload.

Єдина точка доступу до Qdrant для інших модулів (passing, search). Схема
колекції: dense-вектор (nomic-embed-text або інший), sparse-вектор (BM25) і
payload з ключовими полями ValuationRecord + document_id/page для фільтрів
(Етап 1 "Поля в payload Qdrant", Етап 4 "Фільтрований гібридний пошук").
"""
from __future__ import annotations

from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from report_builder.core.config import get_settings

_PAYLOAD_INDEXED_FIELDS = [
    "case_id",
    "document_id",
    "document_type",
    "city",
    "district",
    "object_type",
    "as_of_date",
]


def get_client() -> QdrantClient:
    settings = get_settings()
    return QdrantClient(url=settings.qdrant_url)


def ensure_collection() -> None:
    """Створює колекцію й індекси payload, якщо їх немає. Безпечно викликати повторно."""
    settings = get_settings()
    client = get_client()
    existing = {c.name for c in client.get_collections().collections}
    if settings.qdrant_collection not in existing:
        client.create_collection(
            collection_name=settings.qdrant_collection,
            vectors_config={
                "dense": qmodels.VectorParams(size=768, distance=qmodels.Distance.COSINE),
            },
            sparse_vectors_config={
                "bm25": qmodels.SparseVectorParams(),
            },
        )
    for field_name in _PAYLOAD_INDEXED_FIELDS:
        client.create_payload_index(
            collection_name=settings.qdrant_collection,
            field_name=field_name,
            field_schema=qmodels.PayloadSchemaType.KEYWORD,
        )


def upsert_chunk(
    chunk_id: str,
    dense_vector: list[float],
    sparse_vector: dict[int, float],
    payload: dict[str, Any],
) -> None:
    settings = get_settings()
    client = get_client()
    client.upsert(
        collection_name=settings.qdrant_collection,
        points=[
            qmodels.PointStruct(
                id=chunk_id,
                vector={
                    "dense": dense_vector,
                    "bm25": qmodels.SparseVector(
                        indices=list(sparse_vector.keys()),
                        values=list(sparse_vector.values()),
                    ),
                },
                payload=payload,
            )
        ],
    )
