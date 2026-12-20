# report_builder/agent — контекст для агента

Частина шару 4 "Пошук і агент" (Етап 5). **Переписано 20.12.2026** за рев'ю
плану впровадження: раніше тут був власний кінцевий автомат без залежності
від LangGraph; тепер — справжній `langgraph.graph.StateGraph` з
`interrupt()`/`Command(resume=...)` для пауз на людину і `checkpointer` для
персистентності. Жодного разу не запускалось — сигнатури `langgraph` НЕ
звірені з конкретною версією пакета з requirements.txt.

- `graph.py`:
  - `AgentStep` — enum вузлів графа (значення `.value` = назва вузла
    LangGraph). Містить два порожні слоти-вузли
    `EXTRA_AFTER_ANALOG_CONFIRMATION`/`EXTRA_AFTER_CALCULATION` для майбутніх
    обов'язкових кроків — підключаються через hook, без зміни `_build_graph`.
  - `CaseGraphState` — `TypedDict` стану графа (не dataclass, як раніше) —
    формат, який `StateGraph` очікує нативно.
  - `build_initial_state(...)` — хелпер для `api`, збирає початковий стан з
    чистими значеннями за замовчуванням.
  - `ValuationAgent.__init__` будує граф (`_build_graph`) і компілює його з
    `checkpointer` (`MemorySaver()` за замовчуванням — **живе тільки в
    пам'яті процесу**).
  - `_with_hooks(step, fn)` — обгортає кожен вузол викликами
    `agent.before_<step>`/`agent.after_<step>` з `HookRegistry` (основний
    механізм "додаткового кроку/дії/видозміни" без зміни коду графа).
  - `_await_analog_confirmation`/`_await_template_confirmation` —
    викликають `interrupt(payload)`: граф зупиняється, `payload` повертається
    з `graph.invoke(...)`, продовження — через `resume`/`Command(resume=...)`.
  - Публічний інтерфейс для `api`: `start(initial_state)`, `resume(case_id,
    value)`, `confirm_analogs`/`confirm_template` (тонкі обгортки над
    `resume`), `get_state(case_id)`, `goto_step(case_id, target_step,
    clear_downstream=True)`.
  - `goto_step` реалізовано через `graph.update_state(config, values,
    as_node=target_step.value)` — офіційний спосіб LangGraph форсувати
    наступний вузол; точна поведінка (продовжує з вузла після вказаного чи
    повторює сам вузол) залежить від версії `langgraph`, НЕ перевірено.
  - `_downstream_clear_values` — яке поле стає недійсним при поверненні на
    той чи інший крок; додавати нові гілки тут при появі нових кроків/полів.

## Залежності
Залежить від `core` (у т.ч. `core.hooks`), `search`, `calculation`,
`reporting`, і напряму від пакета `langgraph`. Викликається з `api`.

## Нереалізовано / TODO
- **Найкритичніше**: жодного разу не запускалось. Перед першим реальним
  викликом перевірити, що `langgraph.types.interrupt`/`Command`,
  `graph.update_state(..., as_node=...)` і сигнатура `StateGraph(TypedDict)`
  відповідають встановленій версії `langgraph`.
- `MemorySaver` — замінити на Postgres-backed checkpointer перед
  масштабуванням на кілька процесів/воркерів (справа оцінювача має
  продовжуватись з будь-якого воркера, а не лише з того, що її почав).
- `_select_template` — правила вибору шаблону за типом об'єкта й метою
  (YAML-правила) ще не реалізовані.
- `_with_hooks` виконує хуки синхронно без обробки винятків усередині
  callback-а — якщо зовнішній hook впаде, впаде весь виклик вузла.
- Немає явної обробки `InsufficientAnalogsError` з `search` — проростає до
  виклику `api`.

**Увага:** при зміні графа (вузли/ребра), контракту `CaseGraphState` чи
переході на інший checkpointer онови цей CONTEXT.md у тому ж коміті.
