# report_builder/reporting — контекст для агента

Частина шару 5 "Інтерфейс і результат" (Етап 5). **Теж плейсхолдер
навмисно** — реальні `.docx`-шаблони з полями Jinja (docxtpl) ще не надані;
залежать від архіву старих звітів компанії ("Бібліотека типових розділів").

- `word_builder.py`:
  - `ReportTextGenerator.generate_sections(request)` — хмарний виклик, пише
    текст розділів **з плейсхолдерами** (не з реальними даними). `NotImplementedError`.
  - `PlaceholderRestorer.restore(text, placeholder_map)` — **реалізовано**,
    просте replace плейсхолдер -> оригінал.
  - `ConsistencyChecker.check(docx_path, request)` — звіряє цифри в тексті й
    таблицях (функція з каталогу "Перевірка звіту перед здачею"). `NotImplementedError`.
  - `WordReportBuilder.build(request) -> ReportResult` — оркестратор:
    генерація -> зворотна підстановка -> `_render_docx` (docxtpl, `NotImplementedError`,
    бо немає реєстру шаблонів) -> перевірка узгодженості.
  - **Версіонування** (`core.versioning`): при імпорті реєструється
    `PromptVersion("reporting.section_text", "v1", ...)` (структура промпту —
    типовий розділ + приклад стилю + поля + розрахунок, конкретні джерела
    ще не підключені до `report_builder.archive`) і `WordTemplateVersion(
    "reporting.default_word_template", "v1", file_path=None, ...)` —
    зареєстрована заздалегідь, із `file_path=None` до появи реального файлу.
    `ReportTextGenerator.resolve_prompt_version()` і
    `WordReportBuilder.build()` уже обчислюють версії заздалегідь (до того,
    як `generate_sections`/`_render_docx` впадуть), щоб `ReportResult.
    report_model_name`/`report_prompt_version`/`word_template_version`
    заповнювались правильно, щойно ці методи перестануть бути заглушками.

## Залежності
Залежить від `core`. Викликається з `agent`. `PlaceholderRestorer` читає
`PlaceholderMap`, яку `agent` отримує з `storage` (не з `anonymization`
напряму — щоб не тягнути залежність на хмарний крок).

## Нереалізовано / TODO
- Немає жодного реального `.docx`-шаблону і реєстру `template_id -> шлях` —
  блокер для `_render_docx`.
- `ReportTextGenerator` — реальний хмарний виклик з бібліотекою типових
  розділів компанії як контекстом.
- `ConsistencyChecker` — правила звірки (площа в тексті = площа в таблиці,
  дати узгоджені, аналоги не старші року) ще не написані.

**Увага:** щойно з'являться реальні шаблони — замінити плейсхолдери
реальними класами і одразу оновити цей CONTEXT.md.
