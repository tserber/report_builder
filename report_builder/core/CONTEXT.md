# report_builder/core — контекст для агента

Спільний контур, яким користуються всі інші модулі. Нічого прикладного тут
немає — лише контракти й інфраструктурні дрібниці.

- `schemas.py` — Pydantic-моделі, які є контрактами МІЖ модулями (ingestion,
  parsing, classification, grouping, anonymization, extraction, storage,
  search, agent, calculation, reporting). Будь-яка нова передача даних між
  двома модулями описується тут, а не локальним класом усередині модуля.
  Містить також `VALUATION_RECORD_FIELD_NAMES` — єдиний список назв полів
  `ValuationRecord` (без `case_id` і без полів провенансу
  `extraction_model_name`/`extraction_prompt_version`), яким мають
  користуватись усі, хто ітерує поля об'єкта (`storage.repository.
  CaseRepository.save_fields`, `eval.metrics`), а не `model_dump()` наосліп.
- `versioning.py` — **версіонування промптів/моделей/шаблонів/таксономій/
  правил знеособлення**. `VersionedRegistry[T]` — загальний реєстр історії
  версій одного типу артефакту (остання зареєстрована = latest). П'ять
  глобальних реєстрів-синглтонів: `prompt_registry` (`PromptVersion`),
  `classification_taxonomy_registry` (`ClassificationTaxonomyVersion`),
  `anonymization_ruleset_registry` (`AnonymizationRulesetVersion`),
  `excel_template_registry` (`ExcelTemplateVersion`), `word_template_registry`
  (`WordTemplateVersion`). Кожен модуль (`classification`, `extraction`,
  `anonymization`, `reporting`, `calculation`) реєструє свої версії при
  імпорті у ВЛАСНОМУ файлі — `versioning.py` лише інфраструктура, без жодної
  бізнес-логіки. Результати (`DocumentClassification`, `ValuationRecord`,
  `AnonymizedText`, `CalculationResult`, `ReportResult` у `schemas.py`) несуть
  поля провенансу (`*_model_name`, `*_prompt_version`, `*_version`), щоб
  завжди можна було відповісти "яким саме промптом/моделлю/шаблоном це
  згенеровано".
- `config.py` — єдине місце читання env (`Settings`/`get_settings()`). Інші
  модулі не читають `os.environ` напряму.
- `tracing.py` — декоратор `@traced("step_name")` і контекст `CaseTrace` для
  Langfuse self-hosted (сервіс `langfuse` у `docker-compose.yml`). Лінькі
  створює `Langfuse()`-клієнт, якщо задані `langfuse_public_key`/
  `langfuse_secret_key`; інакше й при будь-якій помилці клієнта — тихо падає
  назад на звичайне логування, щоб спостереження ніколи не валило основний
  потік. Назви методів SDK (`start_span`, `trace`, `span.end`) НЕ звірені з
  реальною версією пакета `langfuse` (не запускалось).
- `exceptions.py` — типізовані винятки, які кидають інші модулі замість
  голого `Exception`/`ValueError`.
- `hooks.py` — `HookRegistry`: спільний механізм точок розширення
  (`register`/`run`/`unregister`/`has_hooks`) за іменованою строкою-ключем
  (напр. `"agent.after_search_analogs"`). Основний споживач зараз —
  `report_builder.agent.ValuationAgent.hooks`, але будь-який інший модуль може
  завести власний `HookRegistry`, щоб дозволити зовнішній код без зміни
  власної логіки (додатковий крок / додаткова дія / видозміна поведінки).

## Залежності
`core` ні від кого не залежить всередині `report_builder/*`. Усі інші модулі можуть
залежати від `core`.

## Нереалізовано / TODO
- `tracing.py` — реальний виклик Langfuse SDK написаний, але жодного разу не
  перевірений запуском; можливі розбіжності з фактичним API встановленої версії.
- `hooks.py` не обробляє винятки всередині callback-ів і не має пріоритетів/
  скасування — розширити, якщо знадобиться хук, що може відмінити крок.
- `Settings` не валідує обов'язковість `cloud_api_key` залежно від
  `cloud_provider` — додати при підключенні реального хмарного виклику.
- `versioning.VersionedRegistry` не валідує семантику рядка версії (можна
  зареєструвати "v1" двічі або "v3" одразу після "v1") — відповідальність
  виклику реєструвати по порядку; немає й способу "видалити"/deprecate
  версію.
- Поля провенансу (`extraction_model_name`/`extraction_prompt_version` на
  `ValuationRecord`, `ruleset_version` на `AnonymizedText`, `model_name`/
  `prompt_version`/`taxonomy_version` на `DocumentClassification`,
  `template_version`/`word_template_version` на `CalculationResult`/
  `ReportResult`) поки НІДЕ не персистуються в Postgres — див.
  `report_builder/storage/CONTEXT.md`.

**Увага:** при будь-якій зміні контрактів/конфігу в цій папці — онови цей
CONTEXT.md у тому ж коміті.
