"""Пошук аналогів: спершу фільтр за полями, потім гібрид (BM25+вектори, RRF),
потім reranker.

Єдина точка, через яку `agent` дістає аналоги — не знає нічого про Qdrant/
BM25/reranker напряму (контракт: AnalogSearchQuery -> AnalogSearchResult).
"""
from __future__ import annotations

from typing import Any

from report_builder.core.config import get_settings
from report_builder.core.exceptions import InsufficientAnalogsError
from report_builder.core.schemas import AnalogSearchQuery, AnalogSearchResult
from report_builder.storage.vector_store import get_client


class OllamaQueryEmbedder:
    """Реальне використання LlamaIndex: ембедінг запиту через
    `llama_index.embeddings.ollama.OllamaEmbedding` (локально, nomic-embed-text
    — та сама модель, що й у старому app.py).

    Лінькі створює клієнт, щоб імпорт цього модуля не вимагав запущеного
    Ollama; помилка станеться лише при фактичному виклику `embed_query`.
    """

    def __init__(self, model_name: str = "nomic-embed-text") -> None:
        self._model_name = model_name
        self._model: Any = None

    def _get_model(self) -> Any:
        if self._model is None:
            from llama_index.embeddings.ollama import OllamaEmbedding

            settings = get_settings()
            self._model = OllamaEmbedding(model_name=self._model_name, base_url=settings.ollama_base_url)
        return self._model

    def embed_query(self, text: str) -> list[float]:
        return self._get_model().get_query_embedding(text)


class FieldFilterBuilder:
    """Перетворює AnalogSearchQuery.filters у Qdrant-фільтр по payload-полях."""

    def build(self, query: AnalogSearchQuery):  # noqa: ANN201 - повертає qdrant Filter
        from qdrant_client.http import models as qmodels

        conditions = []
        for field_filter in query.filters:
            if field_filter.operator == "eq":
                conditions.append(
                    qmodels.FieldCondition(
                        key=field_filter.field_name,
                        match=qmodels.MatchValue(value=field_filter.value),
                    )
                )
            else:
                # gte/lte/range -> точка розширення, поки підтримуємо лише eq.
                raise NotImplementedError(
                    f"Оператор фільтра '{field_filter.operator}' ще не підтриманий."
                )
        return qmodels.Filter(must=conditions) if conditions else None


class ReciprocalRankFuser:
    """Злиття dense і sparse(BM25) ранжувань через RRF (reciprocal rank fusion)."""

    def __init__(self, k: int = 60) -> None:
        self._k = k

    def fuse(
        self, dense_ranking: list[str], sparse_ranking: list[str]
    ) -> list[tuple[str, float]]:
        scores: dict[str, float] = {}
        for ranking in (dense_ranking, sparse_ranking):
            for rank, item_id in enumerate(ranking, start=1):
                scores[item_id] = scores.get(item_id, 0.0) + 1.0 / (self._k + rank)
        return sorted(scores.items(), key=lambda pair: pair[1], reverse=True)


class Reranker:
    """bge-reranker або Cohere Rerank — перечитує топ-20 і лишає топ-5."""

    def rerank(self, query_text: str, candidate_ids: list[str], top_k: int = 5) -> list[str]:
        raise NotImplementedError("Reranker (bge-reranker/Cohere) ще не підключений.")


class HybridAnalogSearch:
    """Оркеструє фільтр -> гібридний пошук -> reranker для пошуку аналогів."""

    def __init__(
        self,
        filter_builder: FieldFilterBuilder | None = None,
        fuser: ReciprocalRankFuser | None = None,
        reranker: Reranker | None = None,
        query_embedder: OllamaQueryEmbedder | None = None,
    ) -> None:
        self._filter_builder = filter_builder or FieldFilterBuilder()
        self._fuser = fuser or ReciprocalRankFuser()
        self._reranker = reranker or Reranker()
        self._query_embedder = query_embedder or OllamaQueryEmbedder()
        self._settings = get_settings()

    def find_analogs(self, query: AnalogSearchQuery) -> list[AnalogSearchResult]:
        qdrant_filter = self._filter_builder.build(query)
        client = get_client()

        dense_hits = self._dense_search(client, query, qdrant_filter)
        sparse_hits = self._sparse_search(client, query, qdrant_filter)

        fused = self._fuser.fuse(
            dense_ranking=[hit_id for hit_id, _ in dense_hits],
            sparse_ranking=[hit_id for hit_id, _ in sparse_hits],
        )
        top_ids = [item_id for item_id, _ in fused[: query.limit]]
        reranked_ids = self._reranker.rerank(query.free_text, top_ids, top_k=5)

        results = self._load_results(client, reranked_ids)
        if len(results) < self._settings.min_analogs_required:
            raise InsufficientAnalogsError(
                f"Знайдено лише {len(results)} аналогів, потрібно мінімум "
                f"{self._settings.min_analogs_required}"
            )
        return results

    def _dense_search(self, client, query: AnalogSearchQuery, qdrant_filter) -> list[tuple[str, float]]:  # noqa: ANN001
        """Dense-гілка гібридного пошуку: ембедінг запиту через LlamaIndex
        (`OllamaQueryEmbedder`) + `qdrant_client.query_points` по named vector
        "dense" (схема колекції — `storage.vector_store.ensure_collection`).

        НЕ перевірено запуском: метод `query_points` і параметр `using=`
        відповідають qdrant-client з підтримкою named vectors — звірити з
        версією пакета з requirements.txt.
        """
        if not query.free_text:
            return []
        vector = self._query_embedder.embed_query(query.free_text)
        response = client.query_points(
            collection_name=self._settings.qdrant_collection,
            query=vector,
            using="dense",
            query_filter=qdrant_filter,
            limit=query.limit,
        )
        return [(str(point.id), point.score) for point in response.points]

    def _sparse_search(self, client, query: AnalogSearchQuery, qdrant_filter) -> list[tuple[str, float]]:  # noqa: ANN001
        raise NotImplementedError("Sparse(BM25)-пошук ще не реалізований.")

    def _load_results(self, client, ids: list[str]) -> list[AnalogSearchResult]:  # noqa: ANN001
        raise NotImplementedError(
            "Завантаження повних AnalogSearchResult (payload -> ValuationRecord) "
            "ще не реалізоване."
        )
