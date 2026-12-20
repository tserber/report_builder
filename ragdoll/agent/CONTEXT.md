# ragdoll/agent — контекст для агента

Частина шару 4 "Пошук і агент" (Етап 5). LangGraph бере кроки, паузи на
людину, стан; LlamaIndex (через `search`/`extraction`) бере документи й
пошук — розподіл з плану, розділ "Де LlamaIndex, а де LangGraph".

- `graph.py`:
  - `AgentStep` — enum кроків графа.
  - `CaseAgentState` — стан одного проходження справи (dataclass у пам'яті;
    **не персистентний** — TODO: LangGraph checkpointer).
  - `ValuationAgent.advance(state)` — виконує один крок, зупиняється на
    `AWAIT_ANALOG_CONFIRMATION`/`AWAIT_TEMPLATE_CONFIRMATION` (кидає
    `RuntimeError`, якщо `advance()` викликано замість `confirm_*`).
  - `confirm_analogs(state, confirmed)` / `confirm_template(state, template_id)`
    — точки, де людина підтверджує (Правило 4).
  - Навмисно НЕ побудовано на `langgraph.graph.StateGraph` — це простий
    кінцевий автомат з таким самим зовнішнім контрактом, щоб `api` міг вже
    зараз покладатись на `advance`/`confirm_*`, а перехід на реальний
    LangGraph (з `interrupt()`, checkpointer) не зламає виклики ззовні.

## Залежності
Залежить від `core`, `search`, `calculation`, `reporting`. Викликається з
`api`.

## Нереалізовано / TODO
- Перехід на реальний `langgraph.graph.StateGraph` з `interrupt()` для пауз
  і checkpointer для персистентності стану ("можна продовжити пізніше" —
  вимога з плану, зараз стан живе тільки в пам'яті процесу).
- `_select_template` — правила вибору шаблону за типом об'єкта й метою
  (YAML-правила, за аналогією з "Чеклістом відсутніх документів") ще не
  реалізовані.
- Немає обробки помилок кроків (`InsufficientAnalogsError` з `search` не
  перехоплюється тут — проростає до виклику `api`).
- `state._pending_query` записується через `setattr` поза оголошеними полями
  dataclass — тимчасовий хак, прибрати, додавши поле `pending_query` в
  `CaseAgentState` явно.

**Увага:** при переході на реальний LangGraph StateGraph онови цей
CONTEXT.md у тому ж коміті.
