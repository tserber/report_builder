# Report Builder — архітектура

Джерело плану: `Report Builder: план розвитку системи оцінки` (Oleh, 19.12.2026).
Цей документ фіксує порядок систем (шарів), модулі всередині кожного шару та
інтерфейси між модулями — до того, як писати код всередині модулів.

## 1. Порядок шарів (top-down, як рухається документ)

```
1. Приймання        -> 2. Обробка (воркери) -> 3. Сховище -> 4. Пошук і агент -> 5. Інтерфейс і результат
         \_______________________________ Моніторинг і доступи (наскрізно) _______________________________/
```

Кожен шар має одну роботу і не лізе в сусідню. Шар 3 (Сховище) — єдине джерело
правди: шари 2 і 4 тільки пишуть/читають туди, не передають дані один одному напряму.

## 2. Модулі по шарах і їхня відповідність Python-пакетам

| Шар | Модуль (пакет) | Відповідальність | Етап плану |
|---|---|---|---|
| 1. Приймання | `report_builder.ingestion` | Прийом файлів (папка/S3), хеш, реєстр `documents` у Postgres, постановка завдання в чергу | Етап 1 |
| 2. Обробка | `report_builder.parsing` | Docling: текст, структура, таблиці, OCR | Етап 1 |
| 2. Обробка | `report_builder.classification` | Тип документа малою Ollama-моделлю через Pydantic | Етап 1 |
| 2. Обробка | `report_builder.grouping` | Групування файлів у справи за адресою/кадастром | Етап 1 |
| 2. Обробка | `report_builder.anonymization` | Регулярки + Presidio/NER + Qwen-контролер, таблиця плейсхолдерів | Етап 2 |
| 2. Обробка | `report_builder.extraction` | Витягування полів об'єкта хмарною моделлю над знеособленим текстом | Етап 3 |
| 3. Сховище | `report_builder.storage` | ORM-моделі Postgres (джерело правди), клієнт Qdrant (шматки + payload) | наскрізно |
| 4. Пошук і агент | `report_builder.search` | Фільтр за полями → гібрид BM25+вектори (RRF) → reranker | Етап 4 |
| 4. Пошук і агент | `report_builder.agent` | LangGraph: кроки, паузи на підтвердження, стан | Етап 5 |
| 5. Інтерфейс/результат | `report_builder.calculation` | Запис полів у іменовані клітинки Excel-шаблону (без формул у Python) | Етап 5 |
| 5. Інтерфейс/результат | `report_builder.reporting` | Збирання Word (docxtpl), повернення плейсхолдерів назад | Етап 5 |
| 5. Інтерфейс/результат | `report_builder.api` | FastAPI — єдиний вхід для бота і майбутнього вебу/Streamlit | наскрізно |
| — | `report_builder.bot` (було `bot.py`) | Telegram-інтерфейс поверх `report_builder.api` | існує |
| Моніторинг | `report_builder.core.tracing` | Langfuse self-hosted хуки | наскрізно |
| — | `report_builder.eval` | Еталонний набір і метрики (Етап 0), ганяється після кожної зміни | Етап 0 |
| — | `report_builder.core` | Спільні Pydantic-схеми (контракти між модулями), конфіг, винятки | наскрізно |

Правило розміщення нового коду: якщо крок бачить сирі (не знеособлені) дані або
не потребує "складної думки" — він живе локально і в межах цих модулів; хмарні
виклики ізольовані в `extraction` і в кроці генерації тексту звіту всередині
`agent`/`reporting` (список див. у плані, розділ «Що локально, а що в хмарі»).

## 3. Інтерфейси між модулями (контракти)

Усі міжмодульні контракти — Pydantic-моделі в `report_builder/core/schemas.py`. Модуль
ніколи не імпортує внутрішні типи іншого модуля — тільки `core.schemas`.
Це дозволяє міняти реалізацію всередині модуля (напр. Docling → інший парсер),
не чіпаючи сусідів.

### 3.1 ingestion → parsing
`IngestedDocument` (шлях у сховищі, document_id, хеш, mime, статус у черзі).

### 3.2 parsing → classification, grouping, anonymization
`ParsedDocument` (document_id, список `ParsedBlock` з типом: heading/paragraph/
table/page-image, номер сторінки, markdown/текст блоку). Таблиці ніколи не
розрізаються і не зливаються з текстом — окремий тип блоку.

### 3.3 classification → grouping, ingestion (registry update)
`DocumentClassification` (document_id, `DocumentType` enum, confidence,
needs_manual_review: bool). Список типів — фіксований enum, модель не вигадує
нових значень (валідація Pydantic відкидає все поза enum).

### 3.4 grouping → storage
`CaseGroup` (case_id, member document_ids, grouping_key: адреса | кадастровий
номер, confidence).

### 3.5 parsing+classification → anonymization
`AnonymizationRequest` (case_id, document_id, блоки тексту для очищення).
Повертає `AnonymizedText` (text_with_placeholders, `PlaceholderMap` — ця мапа
НІКОЛИ не покидає `storage`/локальний контур; у хмару передається лише
`text_with_placeholders`).

### 3.6 anonymization → extraction (хмара)
Вхід: лише `text_with_placeholders` + `ValuationFieldsSchema` (Pydantic-схема
полів об'єкта). Вихід: `ValuationRecord` — кожне поле має `value`,
`source_document_id`, `source_page`, і `value` може бути `None` (порожнє поле
краще за вигадане — правило 2 з плану).

### 3.7 storage ↔ search
`search` читає тільки через `storage.queries` (ніколи напряму SQL/Qdrant-клієнт
поза цим модулем). Контракт запиту: `AnalogSearchQuery` (filters: `FieldFilter`,
text, limit). Контракт відповіді: `AnalogSearchResult` (ranked list, кожен з
`score`, `payload: ValuationRecord`, `source`).

### 3.8 search → agent
`agent` викликає `search.find_analogs(query: AnalogSearchQuery) ->
list[AnalogSearchResult]` і більше нічого про Qdrant/BM25 не знає.

### 3.9 agent → calculation
`CalculationRequest` (template_id, `ValuationRecord`, підтверджені
`AnalogSearchResult`). Повертає `CalculationResult` (шлях до заповненого Excel,
підсумкова вартість — прочитана з Excel, а не порахована в Python — правило 2).

### 3.10 agent → reporting
`ReportRequest` (case_id, `CalculationResult`, `ValuationRecord`, підтверджені
аналоги, `PlaceholderMap` для зворотної підстановки). Повертає шлях до `.docx`.

### 3.11 усі модулі → core.tracing
Декоратор `@traced(step_name)` обгортає виклики LLM/зовнішніх сервісів і пише
в Langfuse self-hosted; не впливає на бізнес-контракт функції.

### 3.12 api → усі модулі
`report_builder.api` — єдина точка входу (і для бота, і пізніше для вебу). Жоден модуль
не викликає `bot.py` напряму; бот ходить тільки в `api`.

## 4. Порядок впровадження (відповідає "Плану дій" з PDF)

**Важливо (виправлено 20.12.2026 за рев'ю плану впровадження):** нижче йдеться
про стан **каркасу** (контракти, класи, сигнатури), а не про готову робочу
логіку. Жоден шар не запускався. Детальний статус кожного модуля — у
`report_builder/CONTEXT.md` і `CONTEXT.md` у корені репозиторію; там видно,
де саме стоїть `NotImplementedError`.

- Етап 0 — `report_builder/eval`: завантаження еталонів з JSON **реалізовано**,
  самі метрики (`_run_classification`/`_run_field_extraction`/
  `_run_anonymization_check`) — `NotImplementedError`, еталонних справ у
  `data/samples/` ще немає.
- Етап 1 — `ingestion` + `parsing` + `classification` + `grouping` +
  `storage`: реєстр документів/справ і приймання файлів у `ingestion` та
  `storage` **реалізовані** без важких зовнішніх залежностей; мапінг
  Docling-документа в `parsing`, виклик Ollama в `classification` і
  розпізнавання адрес у `grouping` — ще `NotImplementedError`/заглушки.
  Каркас готовий приймати реалізацію без переписування контрактів.
- Етап 2+ (anonymization, extraction, search, agent, calculation, reporting,
  повний API/бот) — каркас і контракти готові (`core/schemas.py`), робоча
  логіка в основному `NotImplementedError`; детально — див. CONTEXT.md
  кожного модуля.

## 5. Правила для коду (з розділу «Правила для наступних моделей»)

1. Не переписувати систему з нуля; Qdrant і Telegram-бот лишаються.
2. LLM ніколи не рахує вартість — тільки Excel-шаблон/детермінований Python.
3. Кожна цифра має джерело (document_id + сторінка).
4. Аналоги і шаблон підтверджує людина перед розрахунком.
5. Формули лишаються в Excel, Python пише тільки в іменовані клітинки.
6. Кожна зміна заміряється на еталонному наборі (`report_builder/eval`) до і після.
7. LlamaIndex — для документів і пошуку, LangGraph — для агента.
