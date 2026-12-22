# report_builder/anonymization — контекст для агента

Частина шару 2 "Обробка" (Етап 2). Найчутливіший модуль проєкту: саме він
тримає NDA — усе, що йде в хмару (`extraction`, текст звіту), проходить
тільки через нього.

- `anonymizer.py`:
  - `PlaceholderAllocator` — видає однаковий плейсхолдер (`ОСОБА_1`,
    `АДРЕСА_3`) для однакового значення в межах справи.
  - `RegexAnonymizer` — шар 1, чіткі формати (ЄДРПОУ/8 цифр, ІПН/10 цифр,
    кадастровий номер, телефони `+380...`). **Регулярки ЄДРПОУ/ІПН зараз
    лише "N цифр підряд" — дуже широкі, будуть хибні спрацювання.**
  - `PresidioNerAnonymizer` — шар 2 (Presidio + spaCy/GLiNER), `NotImplementedError`.
  - `QwenControllerAnonymizer` — шар 3, контролер-перевірка залишку чутливих
    даних, `NotImplementedError`.
  - `Anonymizer` — оркестратор трьох шарів; кидає
    `AnonymizationLeakSuspectedError`, якщо контролер підозрює витік.
    `build_placeholder_map` формує `PlaceholderMap`, яка далі зберігається
    через `storage.PlaceholderRepository` і НІКОЛИ не передається в
    `extraction`.
  - **Версіонування** (`core.versioning`): при імпорті реєструється
    `AnonymizationRulesetVersion("anonymization.layers", "v1", ...)` (опис
    складу трьох шарів) і `PromptVersion("anonymization.
    residual_risk_controller", "v1", ...)` для майбутнього промпту
    Qwen-контролера. Результат `anonymize()` несе `ruleset_version` —
    критично для аудиту: якщо колись станеться витік чутливих даних, треба
    точно знати, яким набором правил текст "мав" бути очищений.

## Залежності
Залежить від `core`. Споживає `ParsedBlock` (з `parsing`, через
`core.schemas.AnonymizationRequest`). Результат (`AnonymizedText`) іде в
`extraction`; `PlaceholderMap` іде тільки в `storage`.

## Нереалізовано / TODO
- `PresidioNerAnonymizer.apply` — реальна інтеграція Presidio Analyzer/
  Anonymizer з багатомовною NER-моделлю.
- `QwenControllerAnonymizer.check` — виклик Ollama-моделі як останній рубіж.
- Regex-патерни для ЄДРПОУ (8 цифр) і ІПН (10 цифр) перекриваються з будь-якою
  випадковою 8/10-значною послідовністю (напр. частина номера телефону чи
  дати) — звузити контекстом (ключові слова поруч) перед продакшеном.
- Немає обробки одного й того ж значення з різним написанням (відмінки,
  регістр) — зараз точний збіг рядка.

**Увага:** це найважливіший модуль з точки зору NDA. При будь-якій зміні
regex/шарів онови цей CONTEXT.md у тому ж коміті.
