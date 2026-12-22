# report_builder/extraction — контекст для агента

Частина шару 2 "Обробка" (Етап 3). Єдине місце (разом із генерацією тексту
звіту в `agent`/`reporting`), де дані йдуть у хмару — і лише
**знеособлений** текст (`AnonymizedText.text_with_placeholders`), ніколи
`PlaceholderMap`.

- `field_extractor.py` — `CloudFieldExtractor.extract(case_id,
  anonymized_texts) -> ValuationRecord`. `_call_model` тепер **реально
  використовує LlamaIndex** (`llama_index.core.program.LLMTextCompletionProgram`
  над плоскою Pydantic-схемою `_ExtractedFieldsLLMOutput`), а не лише описує
  намір у коментарі. `_build_llm` (побудова конкретного LlamaIndex LLM-клієнта
  за провайдером) — досі `NotImplementedError`, бо залежить від остаточного
  вибору провайдера. Контракт: порожнє поле `value=None` краще за вигадане
  (Правило 2 з docs/ARCHITECTURE.md).
  **Версіонування** (`core.versioning`): при імпорті реєструється
  `PromptVersion("extraction.valuation_fields", "v1", ...)`.
  `CloudFieldExtractor(model_name=None, prompt_version=None)` — `None` =
  latest на момент виклику; результат (`ValuationRecord`) несе
  `extraction_model_name`/`extraction_prompt_version`. Зміна тексту промпту
  = нова версія (v2), не правка v1 на місці — інакше неможливо відтворити,
  яким промптом були витягнуті поля старої справи.

## Залежності
Залежить від `core` і від пакета `llama-index` (program API). Вхід —
`AnonymizedText` з `anonymization`. Вихід (`ValuationRecord`) іде в `storage`
(через `CaseRepository.save_fields`) і далі в `search`/`agent`.

## Нереалізовано / TODO
- `_build_llm` — конкретний LlamaIndex LLM-клієнт за провайдером (напр.
  `llama_index.llms.groq.Groq`), включно з відповідним `llama-index-llms-*`
  пакетом у requirements.txt (поки не доданий).
- `source_document_id`/`source_page` для кожного поля завжди `None` —
  `LLMTextCompletionProgram` над одним суцільним текстом не може надійно
  вказати документ-джерело; потрібен окремий прохід точкового retrieval по
  чанках справи для кожного заповненого поля (Правило 3: кожна цифра має
  джерело — зараз це правило НЕ виконується для витягнутих полів).
- Немає перевірки NDA-прапорця справи перед викликом хмари — якщо клієнтський
  договір забороняє передачу навіть знеособлених даних, виклик має
  автоматично підмінюватись на локальну модель (план, розділ "NDA"); зараз
  такого перемикача немає.
- `_to_valuation_record` мовчки ігнорує невідомі ключі з відповіді моделі
  (`if not hasattr(...): continue`) — варто логувати це як підозрілий вивід.

**Увага:** цей модуль — межа NDA. При зміні провайдера/контракту виклику
онови цей CONTEXT.md у тому ж коміті.
