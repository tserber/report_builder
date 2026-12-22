# Report Builder (report_builder) — загальний контекст проєкту

Цей файл — верхньорівневий статус-звіт для людини чи наступного агента, яка
відкриває репозиторій вперше. Деталі по кожному модулю — у `report_builder/<модуль>/
CONTEXT.md`, повна архітектура й план впровадження — у `docs/ARCHITECTURE.md`.
Нічого з описаного нижче **не запускалось і не тестувалось** — це кістяк.

**Правило**: при будь-якій подальшій зміні коду — оновлювати CONTEXT.md тієї
папки, де сталася зміна, і цей файл, якщо змінився загальний статус проєкту.

## 1. Що це за проєкт

Джерело вимог — документ плану «Report Builder: план розвитку системи оцінки»
(Oleh, 19.12.2026), наданий користувачем у форматі PDF. Вихідна точка: простий
RAG на ~260 рядків коду (FastAPI + Telegram-бот + Ollama + Qdrant) для
оцінювача нерухомості. Мета: перетворити його на агента-асистента оцінювача,
який:

- приймає впереміш файли справи (техпаспорт, витяг, договір, фото, рахунки),
- сам класифікує, групує й знеособлює їх,
- витягує поля об'єкта,
- знаходить ринкові аналоги,
- рахує вартість через Excel-шаблон (ніколи сам, формулами в Excel),
- віддає готовий звіт у Word,
- увесь час показує оцінювачу, звідки взята кожна цифра, і зупиняється на
  трьох критичних точках для підтвердження людиною (поля, аналоги, шаблон).

Супутня мета автора — показати на співбесіді роботу з LlamaIndex і LangGraph.

## 2. Що зроблено в цій сесії (хронологія)

Робота велась ітеративно, з комітом і пушем у `origin/main` після кожного
завершеного шару (без запуску коду на жодному кроці):

1. **`ad00c51`** — `docs/ARCHITECTURE.md` (порядок 5 шарів, модулі, повний
   перелік міжмодульних інтерфейсів), `report_builder/core` (контракти-схеми,
   конфіг, трасування, винятки), `report_builder/storage` (ORM Postgres + клієнт
   Qdrant), Етап 1: `ingestion` → `parsing` → `classification` → `grouping`.
2. **`63f74ef`** — Етап 2-3: `anonymization` (три шари: regex → Presidio/NER
   → Qwen-контролер, таблиця плейсхолдерів) і `extraction` (єдина межа
   виходу знеособленого тексту в хмарний LLM).
3. **`d9233b7`** — Етап 4-5: `search` (фільтр → гібрид BM25+вектори через
   RRF → reranker), `agent` (кінцевий автомат у стилі LangGraph з паузами на
   людину), `calculation`/`reporting` — навмисні плейсхолдери до появи
   реальних Excel/Word шаблонів компанії.
4. **`46dae7f`** — `api` (FastAPI, єдина точка входу), `bot.py` (Telegram,
   лише переслання в API), `eval` (Етап 0 — еталони й метрики), плюс
   інфраструктура: `docker-compose.yml`, `Dockerfile`, `requirements.txt`,
   `.env.example`, `pyproject.toml`, оновлений `README.md`.
5. **Самостійне рев'ю коду** (AST-перевірка синтаксису й невикористаних
   імпортів без встановлення/запуску залежностей) — знайдено й зафіксовано:
   некоректний FastAPI exception handler (кидав замість повертати Response),
   занадто широкі regex для ЄДРПОУ/ІПН, крихкий спосіб передачі
   проміжного стану в агенті, захардкоджений розмір вектора в Qdrant.
6. **`1d3ed66`** — додано `report_builder/core/hooks.py` (`HookRegistry`) і точки
   розширення в агенті: `before_<step>`/`after_<step>` хуки на кожен крок,
   два порожні слоти (`EXTRA_AFTER_ANALOG_CONFIRMATION`,
   `EXTRA_AFTER_CALCULATION`) під майбутні обов'язкові кроки, і
   `goto_step()` — явний (не рекурсивний) повторний прохід кроку з
   продуманим очищенням застарілих полів стану. Заразом виправлено знайдений
   раніше баг exception handler-а і прибрано крихкий `_pending_query`-хак
   (тепер це оголошене поле `pending_query` у `CaseAgentState`).
7. **`4722eb8`** — прибрано випадково закомічену службову папку `.idea/` і
   додано її в `.gitignore`.

**20.12.2026 — рев'ю плану впровадження (PDF "Report Builder: план
впровадження").** Олег перевірив кістяк і надіслав список розбіжностей.
Виправлення, в хронологічному порядку комітів:

8. **`2cb4a44`** — перейменовано Python-пакет `ragdoll` -> `report_builder`
   (перший пункт чекліста з рев'ю); env-префікс `RAGDOLL_` ->
   `REPORT_BUILDER_`; виправлено колізію перейменування `RagdollError` ->
   `ReportBuilderError`.
9. **`df2d735`** — виправлено перебільшення в `docs/ARCHITECTURE.md` (Етапи
   0/1 були позначені "реалізовано зараз", хоча там заглушки); додано
   self-hosted Langfuse у `docker-compose.yml`; `core/tracing.py` тепер
   реально (хоч і неперевірено) намагається використати Langfuse SDK.
10. **`37d4110`** — `agent` переписано на справжній `langgraph.graph.
    StateGraph` з `interrupt()`/`Command(resume=...)` і `checkpointer`
    (замість власного кінцевого автомата); `api/app.py` оновлено під новий
    інтерфейс агента.
11. **`8d8de55`** — LlamaIndex тепер реально використовується в коді (раніше
    був лише в requirements.txt): `SentenceSplitter` у `parsing.chunking`,
    `LLMTextCompletionProgram` у `extraction`, `OllamaEmbedding` у
    `search.hybrid_search`.
12. **`466b669`** — додано модуль `scraping` (ринкові аналоги зі скрапінгу):
    джерела, fail-closed реєстр умов використання сайтів, нормалізація,
    пайплайн.
13. **`6f211b5`** — додано модуль `archive` (бібліотека типових розділів,
    приклади стилю, база справ зі старих звітів) + нові ORM-таблиці в
    `storage`.
14. Додано модуль `ui` (Streamlit-інтерфейс для оцінювача) і прибрано TODO
    з `bot.py` щодо хардкодженого `_API_BASE_URL` — тепер обидва інтерфейси
    беруть `api_base_url` з `core.config.Settings`.
15. Реалізовано самі формули метрик Етапу 0 (`eval/metrics.py`:
    `classification_accuracy`, `field_extraction_accuracy`,
    `fabricated_field_count`, `count_leaked_sensitive_values`),
    `EvalRunner._run_classification` тепер реально оркеструє живі
    `DoclingParser`/`DocumentClassifier` замість штучного `NotImplementedError`-
    заглушки; додано синтетичний приклад `data/samples/example_case_001.json`
    (перевірений валідацією проти `EvalCase`) і `.gitignore`-правило, що
    реальні еталонні справи (дані клієнтів, NDA) ніколи не комітяться.

Усі пункти зі списку рев'ю ("Чого немає") на 20.12.2026 закриті каркасом;
залишаються ті самі TODO, що й у решті проєкту — підключення реальних
зовнішніх сервісів і даних, яких ще немає.

**22.12.2026 — повне версіонування промптів/моделей/шаблонів.** Запит
користувача: версіонувати всі промпти AI LLM-системи, моделі й "усе, що
можна версіонувати" (без нового підпакета — відкладено на потім).

16. Додано `report_builder/core/versioning.py`: загальний `VersionedRegistry[T]`
    і п'ять глобальних реєстрів — `prompt_registry`, `classification_taxonomy_registry`,
    `anonymization_ruleset_registry`, `excel_template_registry`,
    `word_template_registry`. Кожен модуль (`classification`, `extraction`,
    `anonymization`, `reporting`, `calculation`) реєструє свою поточну
    версію(ї) при імпорті у власному файлі. Контракти (`core/schemas.py`)
    отримали поля провенансу: `DocumentClassification.model_name/
    prompt_version/taxonomy_version`, `ValuationRecord.extraction_model_name/
    extraction_prompt_version`, `AnonymizedText.ruleset_version`,
    `CalculationResult.template_version`, `ReportResult.report_model_name/
    report_prompt_version/word_template_version`. Заразом додано спільну
    константу `VALUATION_RECORD_FIELD_NAMES` і виправлено нею реальний баг:
    `CaseRepository.save_fields` раніше ітерував `record.model_dump()`
    наосліп, що зламалося б об нові плоскі поля провенансу — тепер ітерує
    лише фактичні поля об'єкта.

Кожен крок із цього списку супроводжувався `CONTEXT.md`-файлом у відповідній
підпапці `report_builder/` (і оновленням `report_builder/CONTEXT.md` — зведеної карти).

## 3. Технологічний стек (за планом, станом на зараз — оголошений у коді/конфігах, не запущений)

| Категорія | Технологія | Де в коді |
|---|---|---|
| Веб-фреймворк / API | FastAPI, Uvicorn | `report_builder/api/app.py` |
| Контракти даних | Pydantic v2, pydantic-settings | `report_builder/core/schemas.py`, `config.py` |
| Агент | LangGraph (концептуально; зараз власний кінцевий автомат із сумісним інтерфейсом) | `report_builder/agent/graph.py` |
| Документи/пошук | LlamaIndex — реально використовується (не лише в залежностях) | `parsing.chunking` (SentenceSplitter), `extraction` (LLMTextCompletionProgram), `search.hybrid_search` (OllamaEmbedding) |
| Парсинг/OCR | Docling | `report_builder/parsing/docling_parser.py` |
| Локальні моделі | Ollama (класифікація, контролер знеособлення) | `report_builder/classification`, `report_builder/anonymization` |
| Хмарні моделі | Groq / Anthropic / OpenAI (конфігурується) | `report_builder/extraction/field_extractor.py`, `report_builder/reporting/word_builder.py` |
| Знеособлення | regex (своя реалізація) + Presidio + spaCy/GLiNER | `report_builder/anonymization/anonymizer.py` |
| Реляційна БД | PostgreSQL + SQLAlchemy 2.x ORM | `report_builder/storage/models.py`, `repository.py` |
| Векторна БД | Qdrant (dense + sparse/BM25, RRF-злиття) | `report_builder/storage/vector_store.py`, `report_builder/search/hybrid_search.py` |
| Черга/воркери | Celery + RabbitMQ | `report_builder/ingestion/tasks.py`, `docker-compose.yml` |
| Розрахунок | Excel (openpyxl, LibreOffice headless для перевірки) | `report_builder/calculation/excel_writer.py` |
| Звіт | docxtpl (Word, шаблони Jinja) | `report_builder/reporting/word_builder.py` |
| Бот | python-telegram-bot | `report_builder/bot.py` |
| Спостереження | Langfuse (self-hosted), Sentry | `report_builder/core/tracing.py` |
| Контейнеризація | Docker, Docker Compose | `Dockerfile`, `docker-compose.yml` |
| Точки розширення | власний `HookRegistry` (без зовнішньої бібліотеки) | `report_builder/core/hooks.py` |
| Версіонування | власний `VersionedRegistry` (промпти/моделі/шаблони/таксономії/правила) | `report_builder/core/versioning.py` |

Усі версії пакетів у `requirements.txt` навмисно не зафіксовані — кодова база
ще жодного разу не встановлювалась і не запускалась.

## 4. Поточна структура репозиторію

```
report_builder/
├── CONTEXT.md                 <- цей файл
├── README.md                  <- короткий опис + карта структури
├── docs/
│   └── ARCHITECTURE.md        <- повна архітектура, 5 шарів, інтерфейси, 8 етапів плану
├── docker-compose.yml         <- postgres, qdrant, rabbitmq, ollama, api, worker, bot (не перевірено)
├── Dockerfile                 <- образ під api/worker/bot (не перевірено)
├── requirements.txt           <- залежності без зафіксованих версій
├── pyproject.toml             <- метадані пакета report_builder
├── .env.example                <- усі змінні середовища з report_builder/core/config.py
├── data/
│   ├── cases/                 <- (порожньо) сюди лягають оригінали файлів справ локально
│   └── samples/                <- (порожньо) сюди мають лягти еталонні справи Етапу 0
├── tests/                      <- (порожньо, навмисно — тестів ще не писали)
└── report_builder/
    ├── CONTEXT.md              <- зведена карта стану всіх підпакетів
    ├── __init__.py
    ├── bot.py                  <- Telegram-інтерфейс (хендлери-заглушки)
    ├── ui/                       <- Streamlit-інтерфейс для оцінювача
    ├── core/                   <- контракти, конфіг, трасування, винятки, хуки
    ├── storage/                <- Postgres ORM + репозиторії, клієнт Qdrant
    ├── ingestion/               <- приймання файлів, реєстр, Celery-таска (заглушка)
    ├── parsing/                 <- Docling-обгортка, structural chunking
    ├── classification/          <- тип документа через Ollama (заглушка виклику)
    ├── grouping/                <- групування у справи (кадастр-regex готовий)
    ├── anonymization/           <- 3-шарове знеособлення + плейсхолдери
    ├── extraction/              <- витягування полів (межа хмари)
    ├── scraping/                 <- скрапінг ринкових аналогів (жоден сайт не підключено)
    ├── archive/                   <- шаблони розділів, стиль, база справ зі старих звітів
    ├── search/                  <- гібридний пошук аналогів + розбір запиту
    ├── agent/                   <- справжній LangGraph (StateGraph+interrupt+checkpointer) + хуки
    ├── calculation/             <- запис в Excel (плейсхолдер, чекає шаблони)
    ├── reporting/                <- збирання Word (плейсхолдер, чекає шаблони)
    ├── api/                      <- FastAPI, єдина точка входу
    └── eval/                     <- еталони й метрики (Етап 0)
```

Кожна папка в `report_builder/` має власний `CONTEXT.md` із переліком файлів,
залежностей і списком TODO/NotImplementedError у цій папці.

## 5. Статус по кожному модулю (коротко)

| Модуль | Реалізовано | Головний блокер/TODO |
|---|---|---|
| `core` | контракти, конфіг, винятки, хуки | `tracing.py` — no-op, немає реальної Langfuse-інтеграції |
| `storage` | ORM + репозиторії; схема Qdrant-колекції | немає Alembic-міграцій; пошук у Qdrant ще не тут, а в `search` |
| `ingestion` | хеш, реєстр, копіювання файлу | черга (`tasks.py`) — `NotImplementedError` |
| `parsing` | контракти, структура чанків | мапінг `DoclingDocument -> ParsedBlock` — `NotImplementedError` (найкритичніший TODO шару) |
| `classification` | побудова промпт-контексту, поріг впевненості | виклик Ollama — `NotImplementedError` |
| `grouping` | кадастровий номер (regex) | розпізнавання адрес — заглушка (завжди None) |
| `anonymization` | regex-шар (широкуватий), оркестрація трьох шарів | Presidio/NER і Qwen-контролер — `NotImplementedError` |
| `extraction` | контракт виклику, мапінг у `ValuationRecord` | виклик хмарної моделі — `NotImplementedError` |
| `scraping` | контракти (`RawListing`), пайплайн, fail-closed реєстр ToS | жодного сайту не підключено; запис у Qdrant — `NotImplementedError` |
| `archive` | ORM-таблиці (typical_sections/style_examples/archived_cases) + репозиторій | курація зі старих звітів і векторний пошук по архіву — `NotImplementedError` |
| `search` | фільтр по `eq`, RRF-злиття, dense-пошук через LlamaIndex/Ollama (реалізовано) | sparse(BM25)-пошук і reranker — `NotImplementedError` |
| `agent` | справжній LangGraph (`StateGraph`, `interrupt()`, checkpointer), паузи на людину, хуки, `goto_step` | `_select_template` — `NotImplementedError`; `MemorySaver` — лише в пам'яті процесу; жодного разу не запускався |
| `calculation` | інтерфейс `fill_template` | усе тіло — чекає реальних Excel-шаблонів компанії |
| `reporting` | `PlaceholderRestorer` (реалізовано) | генерація тексту й `_render_docx` — чекають Word-шаблонів |
| `api` | маршрути оголошені, обробник помилок виправлено | тіла `upload_document`/`start_query`/`confirm_analogs`/`rerun_step` — `NotImplementedError` |
| `eval` | завантаження еталонів з JSON, формули метрик (`eval/metrics.py`), 1 синтетичний приклад у `data/samples/` | жива оркестрація по справах (`_run_*` в harness.py) — `NotImplementedError`; реальних еталонних справ немає (NDA, не комітяться) |
| `bot.py` | структура хендлерів, конфіг токена (тепер з `api_base_url`) | пересилання в `api` — `NotImplementedError` |
| `ui` | сайдбар + 6 вкладок (Streamlit), один робочий виклик `/documents` | решта вкладок чекають тіл ендпоінтів `api` |

## 6. Де зберігаються дані (підсумок; детальніше — відповідь у чаті й `docs/ARCHITECTURE.md`)

- **Оригінали файлів справ** — локально, `./data/cases/<case_id>/`
  (`REPORT_BUILDER_STORAGE_ROOT`); у хмарній версії — S3.
- **Реєстр, поля, плейсхолдери, журнал** — PostgreSQL (`storage_root`
  Docker-том локально, RDS на AWS). Таблиця плейсхолдерів ніколи не виходить
  з цього контуру.
- **Шматки/ембедінги** — Qdrant (Docker-том локально, Qdrant Cloud/ECS на AWS).
- **Локальні моделі** — Ollama (окремий Docker-том з вагами).
- **Хмара** — лише знеособлений текст для витягування полів і генерації
  тексту звіту (Groq/Anthropic/OpenAI, конфігурується).
- **Трейси** — Langfuse self-hosted, локально/на тому ж сервері.

## 7. Що НЕ зроблено (свідомо, за межами цієї сесії)

- Жодна зовнішня залежність не встановлювалась, жоден файл коду не
  виконувався, Docker-образи не збирались.
- Немає жодного тесту (`tests/` порожня) — за прямою вказівкою користувача
  в цій сесії: "лише кістяк, без тестів і без проженення коду".
- Немає реальних Excel/Word шаблонів компанії — `calculation`/`reporting`
  тому лишені плейсхолдерами.
- Немає реального еталонного набору справ — лише один синтетичний приклад
  формату (`data/samples/example_case_001.json`); реальні справи (дані
  клієнтів) навмисно не комітяться (`.gitignore`), Етап 0 з плану по суті
  ще не виконаний, лише підготовлений і перевірений каркас під нього.
- Жодна з описаних вище правок (перейменування пакета, LangGraph,
  LlamaIndex, scraping/archive/ui, метрики) теж не запускалась — рев'ю
  плану впровадження від 20.12.2026 виправлене каркасно, так само як і
  решта проєкту.
