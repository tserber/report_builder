# report_builder/extraction — контекст для агента

Частина шару 2 "Обробка" (Етап 3). Єдине місце (разом із генерацією тексту
звіту в `agent`/`reporting`), де дані йдуть у хмару — і лише
**знеособлений** текст (`AnonymizedText.text_with_placeholders`), ніколи
`PlaceholderMap`.

- `field_extractor.py` — `CloudFieldExtractor.extract(case_id,
  anonymized_texts) -> ValuationRecord`. `_call_model` — `NotImplementedError`,
  реальний виклик Groq/Claude/GPT ще не підключений. Контракт: порожнє поле
  `value=None` краще за вигадане (Правило 2 з docs/ARCHITECTURE.md).

## Залежності
Залежить від `core`. Вхід — `AnonymizedText` з `anonymization`. Вихід
(`ValuationRecord`) іде в `storage` (через `CaseRepository.save_fields`) і
далі в `search`/`agent`.

## Нереалізовано / TODO
- `_call_model` — реальна інтеграція (LlamaIndex structured output або
  LlamaExtract, за планом).
- Немає перевірки NDA-прапорця справи перед викликом хмари — якщо клієнтський
  договір забороняє передачу навіть знеособлених даних, виклик має
  автоматично підмінюватись на локальну модель (план, розділ "NDA"); зараз
  такого перемикача немає.
- `_to_valuation_record` мовчки ігнорує невідомі ключі з відповіді моделі
  (`if not hasattr(...): continue`) — варто логувати це як підозрілий вивід.

**Увага:** цей модуль — межа NDA. При зміні провайдера/контракту виклику
онови цей CONTEXT.md у тому ж коміті.
