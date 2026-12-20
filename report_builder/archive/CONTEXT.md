# report_builder/archive — контекст для агента

Новий модуль (додано за рев'ю плану впровадження, 20.12.2026), закриває
прогалину "Бібліотека типових розділів зі старих звітів". Реалізує розділ
плану "Роль архіву старих звітів": старі звіти НЕ є джерелом аналогів (в
Україні аналоги мають бути актуальні на дату оцінки) — архів працює лише як
шаблони, приклади стилю й база справ для повторних об'єктів.

- `section_library.py` — `TypicalSectionType` (опис району, методологія,
  юридичні розділи, припущення й обмеження) і `TypicalSectionLibrary.
  get_examples(section_type) -> list[str]`, читає через `ArchiveRepository`.
  `ingest_from_old_report` (розбір старого звіту на розділи) —
  `NotImplementedError`, це напівручний процес курації, не автопайплайн.
- `style_examples.py` — `StyleExampleRepository`: кілька найкращих звітів як
  приклади стилю; відбір "найкращих" — ручний (`add_example`), автоматичного
  рейтингування немає.
- `legacy_case_index.py` — `LegacyCaseIndex`: база справ для повторних
  об'єктів. `find_by_address` — точний збіг адреси (реалізовано).
  `find_similar_by_description` — векторний пошук "лише зверху" —
  `NotImplementedError`.

Нові ORM-таблиці (у `storage/models.py`, не тут — усі Postgres-моделі
живуть у `storage`): `TypicalSectionRecord`, `StyleExampleRecord`,
`ArchivedCaseRecord`. Доступ — лише через нові методи
`storage.repository.ArchiveRepository` (не окремий репозиторій тут, щоб не
плодити точки доступу до Postgres поза `storage`).

## Залежності
Залежить від `storage` (ArchiveRepository). Споживається `reporting`
(типові розділи й приклади стилю для генерації тексту звіту) і майбутнім
кроком "Групування" (перевірка повторних об'єктів за адресою).

## Нереалізовано / TODO
- `ingest_from_old_report` — курація архіву зі старих файлів ще не написана;
  поки бібліотека/приклади стилю наповнюються лише вручну через
  `ArchiveRepository.save_typical_section`/`save_style_example`.
- `find_similar_by_description` — потрібна окрема (менша) Qdrant-колекція
  для архівних описів, щоб не змішувати її з колекцією ринкових аналогів
  (`search`/`scraping`).
- Немає інтеграції з `reporting.word_builder.ReportTextGenerator` —
  генератор тексту звіту поки не бере приклади з цього модуля (TODO в
  `report_builder/reporting/CONTEXT.md` теж варто оновити, коли це підключиться).
- `ArchivedCaseRecord.value_amount` зберігається як рядок (`String`), а не
  число — свідоме спрощення каркасу, звірити з потребами розрахунку перед
  реальним використанням.

**Увага:** при зміні таблиць архіву (`storage/models.py`) чи контракту цього
модуля онови цей CONTEXT.md у тому ж коміті.
