# report_builder/api — контекст для агента

Шар 5 "Інтерфейс і результат", єдина точка входу: і Telegram-бот (`bot.py` в
корені пакета), і майбутній Streamlit/веб ходять лише сюди, ніколи напряму
в `agent`/`ingestion`/інші модулі.

- `app.py` — FastAPI застосунок. Ендпоінти:
  - `POST /cases/{case_label}/documents` — завантаження файлу (крок 1 плану).
  - `POST /cases/{case_id}/query` — запуск агента на запит оцінювача.
  - `POST /cases/{case_id}/confirm-analogs` — підтвердження аналогів (крок 6).
  - `POST /cases/{case_id}/rerun-step` — точка розширення для повторного
    проходу кроку (викликає `ValuationAgent.goto_step`, не рекурсія —
    див. `report_builder/agent/CONTEXT.md`).
  - `GET /health`.
  - Усі основні ендпоінти навмисно `NotImplementedError` — залежать від
    завершення `ingestion`/`agent` інтеграції (конкретно: збереження
    `UploadFile` на диск, ініціалізація `CaseAgentState` з реальними
    `ValuationRecord`/`PlaceholderMap` зі `storage`).
  - `_case_states: dict[str, CaseAgentState]` — стан агента в пам'яті процесу,
    **не переживе рестарт і не працює з кількома воркерами**.

## Залежності
Залежить від `core`, `ingestion`, `agent`. Усе інше (`storage`, `search`,
`calculation`, `reporting`) — транзитивно через `agent`.

## Нереалізовано / TODO
- `upload_document`, `start_query`, `confirm_analogs`, `rerun_step` — тіла
  ендпоінтів.
- `_case_states` має переїхати в персистентне сховище разом з LangGraph
  checkpointer (див. `report_builder/agent/CONTEXT.md`).
- `report_builder_error_handler` тепер повертає `JSONResponse` (виправлено), але
  досі НЕ перевірено запуском додатку.
- Немає автентифікації/ролей (план, функція "Доступи").

**Увага:** при зміні ендпоінтів чи контракту стану агента онови цей
CONTEXT.md у тому ж коміті.
