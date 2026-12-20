# ragdoll/core — контекст для агента

Спільний контур, яким користуються всі інші модулі. Нічого прикладного тут
немає — лише контракти й інфраструктурні дрібниці.

- `schemas.py` — Pydantic-моделі, які є контрактами МІЖ модулями (ingestion,
  parsing, classification, grouping, anonymization, extraction, storage,
  search, agent, calculation, reporting). Будь-яка нова передача даних між
  двома модулями описується тут, а не локальним класом усередині модуля.
- `config.py` — єдине місце читання env (`Settings`/`get_settings()`). Інші
  модулі не читають `os.environ` напряму.
- `tracing.py` — декоратор `@traced("step_name")` і контекст `CaseTrace` для
  Langfuse self-hosted. Поки no-op логер (реальна інтеграція з Langfuse SDK —
  TODO), але інтерфейс уже стабільний.
- `exceptions.py` — типізовані винятки, які кидають інші модулі замість
  голого `Exception`/`ValueError`.

## Залежності
`core` ні від кого не залежить всередині `ragdoll/*`. Усі інші модулі можуть
залежати від `core`.

## Нереалізовано / TODO
- Реальна інтеграція `tracing.py` з Langfuse SDK (зараз no-op логування).
- `Settings` не валідує обов'язковість `cloud_api_key` залежно від
  `cloud_provider` — додати при підключенні реального хмарного виклику.

**Увага:** при будь-якій зміні контрактів/конфігу в цій папці — онови цей
CONTEXT.md у тому ж коміті.
