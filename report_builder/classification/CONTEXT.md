# report_builder/classification — контекст для агента

Частина шару 2 "Обробка". Визначає тип документа (`DocumentType` з
`report_builder.core.schemas`) малою локальною моделлю через Ollama.

- `classifier.py` — `DocumentClassifier.classify(parsed, original_filename) ->
  DocumentClassification`. Бере назву файлу й перші 2 сторінки (не весь
  документ). `_call_model` — `NotImplementedError`, реальний HTTP-виклик до
  Ollama ще не підключений.
  **Версіонування** (`core.versioning`): при імпорті модуля реєструється
  `PromptVersion("classification.document_type", "v1", ...)` і
  `ClassificationTaxonomyVersion("classification.document_type", "v1", ...)`.
  `DocumentClassifier(model_name=None, prompt_version=None,
  taxonomy_version=None)` — `None` означає "взяти latest на момент виклику";
  результат (`DocumentClassification`) несе `model_name`/`prompt_version`/
  `taxonomy_version`, якими фактично класифіковано. Зміна тексту промпту чи
  списку типів = нова версія (`v2`), не правка `v1` на місці.

## Залежності
Залежить від `core` (schemas, config) і від `ParsedDocument` з `parsing`
(але не імпортує сам пакет `parsing`, лише тип зі `core.schemas`).
Результат (`DocumentClassification`) пишеться в `storage` через
`DocumentRepository.apply_classification` і використовується `grouping`.

## Нереалізовано / TODO
- `_call_model` — виклик Ollama зі структурованим JSON-виводом.
- Список значень `DocumentType` у `core/schemas.py` — плейсхолдер; план
  вимагає скласти його після прогону ~100 реальних файлів (Етап 1), а не
  "з голови". При уточненні списку — оновити enum І зареєструвати нову
  `ClassificationTaxonomyVersion` (v2), а не редагувати v1 на місці.
- Поріг `classification_confidence_threshold` (core/config.py) не
  відкалібрований на реальних даних.

**Увага:** при зміні списку типів документів або логіки порогу онови цей
CONTEXT.md у тому ж коміті.
