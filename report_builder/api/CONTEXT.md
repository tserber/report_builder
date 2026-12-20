# report_builder/api — контекст для агента

Шар 5 "Інтерфейс і результат", єдина точка входу: і Telegram-бот (`bot.py` в
корені пакета), і майбутній Streamlit/веб ходять лише сюди, ніколи напряму
в `agent`/`ingestion`/інші модулі.

- `app.py` — FastAPI застосунок. Ендпоінти:
  - `POST /cases/{case_label}/documents` — завантаження файлу (крок 1 плану).
  - `POST /cases/{case_id}/query` — запуск агента (`_agent.start(...)`) на
    запит оцінювача.
  - `POST /cases/{case_id}/confirm-analogs` — підтвердження аналогів (крок 6);
    продовжує LangGraph-checkpoint через `_agent.confirm_analogs`.
  - `POST /cases/{case_id}/rerun-step` — точка розширення для повторного
    проходу кроку (`_agent.goto_step`, не рекурсія — див.
    `report_builder/agent/CONTEXT.md`).
  - `GET /cases/{case_id}/state` — знімок поточного стану графа
    (`_agent.get_state`), щоб показати оцінювачу, на якому кроці справа.
  - `GET /health`.
  - Усі основні ендпоінти навмисно `NotImplementedError` — залежать від
    завершення `ingestion`/`agent` інтеграції (збереження `UploadFile` на
    диск, ініціалізація `CaseGraphState` через `build_initial_state(...)` з
    реальними `ValuationRecord`/`PlaceholderMap` зі `storage`).
  - **Окремого `_case_states` більше немає** (був у попередній версії, коли
    агент був власним кінцевим автоматом у пам'яті). Стан тепер тримає сам
    `ValuationAgent` через LangGraph `checkpointer`, ключований `case_id`
    як `thread_id`.

## Залежності
Залежить від `core`, `ingestion`, `agent`. Усе інше (`storage`, `search`,
`calculation`, `reporting`) — транзитивно через `agent`.

## Нереалізовано / TODO
- `upload_document`, `start_query`, `confirm_analogs`, `rerun_step`,
  `get_case_state` — тіла ендпоінтів.
- `ValuationAgent` зараз використовує `MemorySaver` (в пам'яті одного
  процесу) — поки це не замінено на Postgres-backed checkpointer, цей API
  не можна запускати в кількох воркерах/репліках без втрати стану справ.
- `report_builder_error_handler` повертає `JSONResponse` коректно (виправлено
  раніше), але жодного разу не перевірено запуском додатку — як і весь граф
  агента (`report_builder/agent/CONTEXT.md`: сигнатури LangGraph не звірені).
- Немає автентифікації/ролей (план, функція "Доступи").

**Увага:** при зміні ендпоінтів чи контракту стану агента онови цей
CONTEXT.md у тому ж коміті.
