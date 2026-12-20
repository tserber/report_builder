# report_builder/ingestion — контекст для агента

Шар 1 "Приймання". Приймає файли від оцінювача (майбутній Streamlit/веб) або
від Telegram-бота, рахує хеш проти дублікатів, копіює у `storage_root`,
реєструє в Postgres через `report_builder.storage.repository.DocumentRepository`,
ставить завдання в чергу для `report_builder.parsing`.

- `service.py` — `IngestionService.ingest_file(path, case_label)`. Повертає
  `IngestedDocument` (report_builder.core.schemas). Кидає `DuplicateDocumentError`
  при повторному sha256.
- `tasks.py` — `celery_app` і `process_document_task` (контракт Celery-таски
  для сервісу `worker` у docker-compose.yml). Сама таска — `NotImplementedError`.

## Залежності
Залежить від `core`, `storage`. Від нього залежить `api` (і далі `bot`).
Передає результат далі в чергу -> `parsing` (через завдання Celery, ще не
реалізовано).

## Нереалізовано / TODO
- `_enqueue_processing` навмисно кидає `NotImplementedError` — сама Celery-
  таска (`tasks.py:process_document_task`) теж ще не виконує реальну роботу;
  дивись `docker-compose.yml` для сервісу `worker`.
- Немає обробки директорій/архівів (zip) — зараз лише один файл за раз.
- Немає ліміту розміру файлу і перевірки MIME проти дозволеного списку.

**Увага:** при зміні контракту `ingest_file` або механізму черги онови цей
CONTEXT.md у тому ж коміті.
