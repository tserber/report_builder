# report_builder/search — контекст для агента

Частина шару 4 "Пошук і агент" (Етап 4). `agent` викликає тільки
`HybridAnalogSearch.find_analogs(query) -> list[AnalogSearchResult]` і більше
нічого не знає про Qdrant/BM25/reranker.

- `hybrid_search.py`:
  - `OllamaQueryEmbedder` — **реальне використання LlamaIndex**:
    `llama_index.embeddings.ollama.OllamaEmbedding` (nomic-embed-text,
    локально). Клієнт створюється лінькі, щоб сам імпорт модуля не вимагав
    запущеного Ollama.
  - `FieldFilterBuilder` — `AnalogSearchQuery.filters` -> Qdrant `Filter`.
    Підтримує лише `operator="eq"`, `gte/lte/range` кидають `NotImplementedError`.
  - `ReciprocalRankFuser` — RRF злиття dense+sparse ранжувань, **реалізовано**.
  - `Reranker` — bge-reranker/Cohere, `NotImplementedError`.
  - `HybridAnalogSearch` — оркестратор. `_dense_search` **реалізовано**
    (ембедінг через `OllamaQueryEmbedder` + `qdrant_client.query_points` по
    named vector "dense" — НЕ перевірено запуском, звірити `query_points`/
    `using=` з версією qdrant-client). `_sparse_search`, `_load_results` —
    усі ще `NotImplementedError`. Кидає `InsufficientAnalogsError`, якщо
    фінальних аналогів менше `settings.min_analogs_required`.
- `query_parser.py` — `QueryToFilterParser.parse(case_id, free_text) ->
  AnalogSearchQuery`. Той самий підхід, що й у `classification` (структурований
  вивід малою моделлю), але для запиту оцінювача. `NotImplementedError`.

## Залежності
Залежить від `core` і `storage.vector_store` (клієнт Qdrant). Викликається
з `agent`.

## Нереалізовано / TODO
- `_sparse_search`/`_load_results` — реальні виклики Qdrant Query API
  (найкритичніший залишок TODO шару 4, Етап 4 "Фільтрований гібридний
  пошук" позначено як критичний вплив у плані). `_dense_search` вже написано,
  але не перевірено запуском.
- `Reranker` — немає інтеграції з bge-reranker чи Cohere Rerank.
- `FieldFilterBuilder` не підтримує діапазони (площа 50-70 м²) — лише `eq`.
- `QueryToFilterParser` — розбір запиту на поля ще не реалізований.
- Немає попередження про слабкі аналоги (менше 3 або великий розкид ціни) —
  це функція з каталогу (план), ще не має свого модуля/точки підключення.

**Увага:** при зміні контракту пошуку чи додаванні reranker/ембедінгів
онови цей CONTEXT.md у тому ж коміті.
