# report_builder/storage — контекст для агента

Шар 3 "Сховище" — єдине джерело правди. Інші модулі не пишуть SQL і не
створюють `QdrantClient` самостійно — тільки через функції/класи тут.

- `models.py` — SQLAlchemy ORM (Postgres): `DocumentRecord`, `CaseRecord`,
  `PlaceholderRecord` (ніколи не читається кодом, що ходить у хмару),
  `ValuationFieldRecord` (по одному рядку на поле, з джерелом file+page),
  `AuditLogRecord`, і таблиці архіву старих звітів (план, "Роль архіву
  старих звітів"): `TypicalSectionRecord`, `StyleExampleRecord`,
  `ArchivedCaseRecord` — усі три споживаються модулем `report_builder.archive`.
- `repository.py` — публічний API поверх `models.py`: `DocumentRepository`,
  `CaseRepository`, `PlaceholderRepository`, `ArchiveRepository`. Приймає/
  повертає типи з `report_builder.core.schemas`, ніколи не "просвічує"
  SQLAlchemy-класи назовні. `create_schema()` — тимчасовий спосіб створити
  таблиці (Alembic — TODO).
- `vector_store.py` — клієнт Qdrant: `ensure_collection()`,
  `upsert_chunk(...)`. Колекція має dense + sparse(BM25) вектори і
  індексований payload (ключові поля ValuationRecord) для фільтра перед
  гібридним пошуком (Етап 4).

## Залежності
Залежить від `report_builder.core` (schemas, config). Від нього залежать:
`ingestion`, `classification`, `grouping`, `anonymization`, `extraction`,
`search`, `archive`.

## Нереалізовано / TODO
- Немає Alembic-міграцій — `create_schema()` лише `create_all`, не підходить
  для еволюції схеми в проді.
- `vector_store.py` не має функції пошуку (`search`) — вона з'явиться разом
  з модулем `report_builder/search` (Етап 4, гібрид BM25+вектори+RRF).
- Розмір dense-вектора (768) захардкоджений під nomic-embed-text; якщо
  модель ембедінгів зміниться — оновити тут і в міграції колекції.

**Увага:** при зміні таблиць/колекції онови цей CONTEXT.md у тому ж коміті.
