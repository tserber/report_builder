"""Агент на СПРАВЖНЬОМУ LangGraph: `StateGraph`, `interrupt()` для пауз на
людину, `checkpointer` для персистентності стану ("можна продовжити пізніше").

УВАГА: написано проти публічного API `langgraph` (StateGraph/START/END,
`langgraph.types.interrupt`/`Command`, `graph.update_state(..., as_node=...)`,
`MemorySaver`), але жодного разу НЕ запускалось. Точні сигнатури звірити з
версією `langgraph` із requirements.txt перед першим реальним використанням
(попередня версія цього файлу була власним кінцевим автоматом без залежності
від langgraph — замінена цією версією за рев'ю плану впровадження).

`agent` не знає внутрішньої реалізації `search`/`calculation`/`reporting` —
тільки їхні публічні класи й контракти з `core.schemas` (Інтерфейс 3.8-3.10).

## Точки розширення (hook points)

Кожен вузол графа обгорнутий `_with_hooks`, тож має дві іменовані точки в
`core.hooks.HookRegistry`: `agent.before_<step>` і `agent.after_<step>`.
Callback отримує і повертає стан (dict) — може додати дані, викликати
зовнішній сервіс чи навіть підмінити значення полів перед наступним вузлом.

Два порожні вузли-слоти (`EXTRA_AFTER_ANALOG_CONFIRMATION`,
`EXTRA_AFTER_CALCULATION`) — місця для майбутніх обов'язкових кроків без
переписування графа: новий крок підключається через hook, а не через зміну
`_build_graph`.

Повторний прохід кроку ("відкат", НЕ рекурсія) — `ValuationAgent.goto_step`,
через `graph.update_state(..., as_node=target_step)` з насильним "перемотуванням"
checkpoint-а назад, після чого виклик коду сам викликає `resume`/`start` знову.
"""
from __future__ import annotations

import logging
from enum import Enum
from typing import Any, NotRequired, Optional, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from report_builder.calculation.excel_writer import ExcelTemplateWriter
from report_builder.core.hooks import HookRegistry
from report_builder.core.schemas import (
    AnalogSearchQuery,
    AnalogSearchResult,
    CalculationRequest,
    CalculationResult,
    PlaceholderMap,
    ReportRequest,
    ReportResult,
    ValuationRecord,
)
from report_builder.reporting.word_builder import WordReportBuilder
from report_builder.search.hybrid_search import HybridAnalogSearch
from report_builder.search.query_parser import QueryToFilterParser

logger = logging.getLogger("report_builder.agent")


class AgentStep(str, Enum):
    PARSE_QUERY = "parse_query"
    SEARCH_ANALOGS = "search_analogs"
    AWAIT_ANALOG_CONFIRMATION = "await_analog_confirmation"
    SELECT_TEMPLATE = "select_template"
    AWAIT_TEMPLATE_CONFIRMATION = "await_template_confirmation"
    CALCULATE = "calculate"
    GENERATE_REPORT = "generate_report"
    DONE = "done"

    # Порожні слоти для майбутніх обов'язкових кроків (план, каталог функцій:
    # "попередження про слабкі аналоги", "чекліст відсутніх документів" тощо).
    # Самі нічого не роблять (`_extra_slot`) — логіка підключається хуком.
    EXTRA_AFTER_ANALOG_CONFIRMATION = "extra_after_analog_confirmation"
    EXTRA_AFTER_CALCULATION = "extra_after_calculation"


class CaseGraphState(TypedDict):
    """Стан графа LangGraph для однієї справи.

    На відміну від попередньої версії (`@dataclass CaseAgentState`), це
    TypedDict — формат, який `StateGraph` очікує нативно. Персистентність
    забезпечує checkpointer (`MemorySaver` зараз, Postgres-backed — TODO),
    а не сам цей клас.
    """

    case_id: str
    free_text_query: str
    record: ValuationRecord
    placeholder_map: PlaceholderMap
    pending_query: NotRequired[Optional[AnalogSearchQuery]]
    candidate_analogs: NotRequired[list[AnalogSearchResult]]
    confirmed_analogs: NotRequired[list[AnalogSearchResult]]
    selected_template_id: NotRequired[Optional[str]]
    calculation: NotRequired[Optional[CalculationResult]]
    report: NotRequired[Optional[ReportResult]]
    custom_data: NotRequired[dict[str, Any]]


def build_initial_state(
    case_id: str,
    free_text_query: str,
    record: ValuationRecord,
    placeholder_map: PlaceholderMap,
) -> CaseGraphState:
    """Допоміжна функція для `api`: збирає початковий стан графа з чистими
    значеннями за замовчуванням для всіх необов'язкових полів."""
    return CaseGraphState(
        case_id=case_id,
        free_text_query=free_text_query,
        record=record,
        placeholder_map=placeholder_map,
        pending_query=None,
        candidate_analogs=[],
        confirmed_analogs=[],
        selected_template_id=None,
        calculation=None,
        report=None,
        custom_data={},
    )


class ValuationAgent:
    """Побудова й виконання LangGraph-графа кроків оцінки справи."""

    def __init__(
        self,
        query_parser: QueryToFilterParser | None = None,
        search: HybridAnalogSearch | None = None,
        excel_writer: ExcelTemplateWriter | None = None,
        word_builder: WordReportBuilder | None = None,
        hooks: HookRegistry | None = None,
        checkpointer: Any | None = None,
    ) -> None:
        self._query_parser = query_parser or QueryToFilterParser()
        self._search = search or HybridAnalogSearch()
        self._excel_writer = excel_writer or ExcelTemplateWriter()
        self._word_builder = word_builder or WordReportBuilder()
        self.hooks = hooks or HookRegistry()
        # TODO: MemorySaver живе в пам'яті одного процесу — замінити на
        # Postgres-backed checkpointer (напр. langgraph.checkpoint.postgres.
        # PostgresSaver) перед запуском більш ніж одного воркера/реплікою.
        self._checkpointer = checkpointer or MemorySaver()
        self._graph = self._build_graph().compile(checkpointer=self._checkpointer)

    # ------------------------------------------------------------------
    # Побудова графа
    # ------------------------------------------------------------------

    def _build_graph(self) -> StateGraph:
        graph = StateGraph(CaseGraphState)

        graph.add_node(AgentStep.PARSE_QUERY.value, self._with_hooks(AgentStep.PARSE_QUERY, self._parse_query))
        graph.add_node(AgentStep.SEARCH_ANALOGS.value, self._with_hooks(AgentStep.SEARCH_ANALOGS, self._search_analogs))
        graph.add_node(
            AgentStep.AWAIT_ANALOG_CONFIRMATION.value,
            self._with_hooks(AgentStep.AWAIT_ANALOG_CONFIRMATION, self._await_analog_confirmation),
        )
        graph.add_node(
            AgentStep.EXTRA_AFTER_ANALOG_CONFIRMATION.value,
            self._with_hooks(AgentStep.EXTRA_AFTER_ANALOG_CONFIRMATION, self._extra_slot),
        )
        graph.add_node(AgentStep.SELECT_TEMPLATE.value, self._with_hooks(AgentStep.SELECT_TEMPLATE, self._select_template))
        graph.add_node(
            AgentStep.AWAIT_TEMPLATE_CONFIRMATION.value,
            self._with_hooks(AgentStep.AWAIT_TEMPLATE_CONFIRMATION, self._await_template_confirmation),
        )
        graph.add_node(AgentStep.CALCULATE.value, self._with_hooks(AgentStep.CALCULATE, self._calculate))
        graph.add_node(
            AgentStep.EXTRA_AFTER_CALCULATION.value,
            self._with_hooks(AgentStep.EXTRA_AFTER_CALCULATION, self._extra_slot),
        )
        graph.add_node(AgentStep.GENERATE_REPORT.value, self._with_hooks(AgentStep.GENERATE_REPORT, self._generate_report))

        graph.add_edge(START, AgentStep.PARSE_QUERY.value)
        graph.add_edge(AgentStep.PARSE_QUERY.value, AgentStep.SEARCH_ANALOGS.value)
        graph.add_edge(AgentStep.SEARCH_ANALOGS.value, AgentStep.AWAIT_ANALOG_CONFIRMATION.value)
        graph.add_edge(AgentStep.AWAIT_ANALOG_CONFIRMATION.value, AgentStep.EXTRA_AFTER_ANALOG_CONFIRMATION.value)
        graph.add_edge(AgentStep.EXTRA_AFTER_ANALOG_CONFIRMATION.value, AgentStep.SELECT_TEMPLATE.value)
        graph.add_edge(AgentStep.SELECT_TEMPLATE.value, AgentStep.AWAIT_TEMPLATE_CONFIRMATION.value)
        graph.add_edge(AgentStep.AWAIT_TEMPLATE_CONFIRMATION.value, AgentStep.CALCULATE.value)
        graph.add_edge(AgentStep.CALCULATE.value, AgentStep.EXTRA_AFTER_CALCULATION.value)
        graph.add_edge(AgentStep.EXTRA_AFTER_CALCULATION.value, AgentStep.GENERATE_REPORT.value)
        graph.add_edge(AgentStep.GENERATE_REPORT.value, END)

        return graph

    def _with_hooks(self, step: AgentStep, fn):  # noqa: ANN001, ANN202
        """Обгортає вузол хуками `agent.before_<step>`/`agent.after_<step>`."""

        def wrapped(state: CaseGraphState) -> dict:
            hooked_state = self.hooks.run(f"agent.before_{step.value}", dict(state))
            result = fn({**state, **hooked_state})
            merged = {**state, **hooked_state, **(result or {})}
            after = self.hooks.run(f"agent.after_{step.value}", merged)
            # Повертаємо лише дельту понад вхідний стан — так очікує LangGraph.
            return {k: v for k, v in after.items() if state.get(k) is not v}

        return wrapped

    def _extra_slot(self, state: CaseGraphState) -> dict:
        """No-op сам по собі: уся логіка підключається через хуки на цей крок."""
        return {}

    # ------------------------------------------------------------------
    # Вузли графа
    # ------------------------------------------------------------------

    def _parse_query(self, state: CaseGraphState) -> dict:
        query = self._query_parser.parse(state["case_id"], state["free_text_query"])
        return {"pending_query": query, "candidate_analogs": []}

    def _search_analogs(self, state: CaseGraphState) -> dict:
        pending_query = state.get("pending_query")
        if pending_query is None:
            raise RuntimeError(
                "search_analogs викликано без pending_query — переконайтесь, "
                "що parse_query відпрацював першим."
            )
        candidate_analogs = self._search.find_analogs(pending_query)
        return {"candidate_analogs": candidate_analogs}

    def _await_analog_confirmation(self, state: CaseGraphState) -> dict:
        """Пауза на людину (план, крок 6): оцінювач прибирає зайве/додає своє.

        `interrupt(...)` зупиняє виконання графа й повертає payload назовні
        (у результат `graph.invoke`); подальший виклик
        `ValuationAgent.resume(thread_id, confirmed_analogs)` продовжує звідси,
        і значення, передане в `Command(resume=...)`, стає поверненням
        `interrupt(...)` нижче.
        """
        confirmed: list[AnalogSearchResult] = interrupt(
            {"step": AgentStep.AWAIT_ANALOG_CONFIRMATION.value, "candidate_analogs": state.get("candidate_analogs", [])}
        )
        return {"confirmed_analogs": confirmed}

    def _select_template(self, state: CaseGraphState) -> dict:
        """Правила за типом об'єкта й метою обирають шаблон, людина підтверджує."""
        raise NotImplementedError(
            "Вибір Excel-шаблону за типом об'єкта й метою ще не реалізований "
            "(правила YAML — точка розширення)."
        )

    def _await_template_confirmation(self, state: CaseGraphState) -> dict:
        selected_template_id: str = interrupt(
            {"step": AgentStep.AWAIT_TEMPLATE_CONFIRMATION.value, "proposed_template_id": state.get("selected_template_id")}
        )
        return {"selected_template_id": selected_template_id}

    def _calculate(self, state: CaseGraphState) -> dict:
        request = CalculationRequest(
            case_id=state["case_id"],
            template_id=state.get("selected_template_id") or "",
            record=state["record"],
            confirmed_analogs=state.get("confirmed_analogs", []),
        )
        calculation = self._excel_writer.fill_template(request)
        return {"calculation": calculation}

    def _generate_report(self, state: CaseGraphState) -> dict:
        calculation = state.get("calculation")
        if calculation is None:
            raise RuntimeError("generate_report викликано без завершеного розрахунку.")
        request = ReportRequest(
            case_id=state["case_id"],
            calculation=calculation,
            record=state["record"],
            confirmed_analogs=state.get("confirmed_analogs", []),
            placeholder_map=state["placeholder_map"],
        )
        report = self._word_builder.build(request)
        return {"report": report}

    # ------------------------------------------------------------------
    # Публічний інтерфейс для `api`
    # ------------------------------------------------------------------

    def _config(self, case_id: str) -> dict:
        return {"configurable": {"thread_id": case_id}}

    def start(self, initial_state: CaseGraphState) -> dict:
        """Запускає граф для нової справи (до першого `interrupt()`)."""
        return self._graph.invoke(initial_state, config=self._config(initial_state["case_id"]))

    def resume(self, case_id: str, resume_value: Any) -> dict:
        """Продовжує граф після паузи `interrupt()` (підтвердження людини)."""
        return self._graph.invoke(Command(resume=resume_value), config=self._config(case_id))

    def confirm_analogs(self, case_id: str, confirmed: list[AnalogSearchResult]) -> dict:
        """Зручна обгортка над `resume` для кроку підтвердження аналогів."""
        return self.resume(case_id, confirmed)

    def confirm_template(self, case_id: str, template_id: str) -> dict:
        """Зручна обгортка над `resume` для кроку підтвердження шаблону."""
        return self.resume(case_id, template_id)

    def get_state(self, case_id: str) -> Any:
        """Повертає поточний знімок стану графа (для `api`, щоб показати
        оцінювачу, на якому кроці зупинилась справа)."""
        return self._graph.get_state(self._config(case_id))

    # ------------------------------------------------------------------
    # Повторний прохід кроку ("відкат", без рекурсії)
    # ------------------------------------------------------------------

    def goto_step(
        self,
        case_id: str,
        target_step: AgentStep,
        *,
        clear_downstream: bool = True,
    ) -> dict:
        """Явно перемотує checkpoint назад на вказаний крок для повторного проходу.

        Реалізовано через `graph.update_state(config, values, as_node=...)` —
        офіційний спосіб LangGraph форсувати, з якого вузла продовжиться
        наступний `start`/`resume`. Це НЕ рекурсивний виклик: лише зміна
        checkpoint-а, після чого викликач сам викликає `start`/`resume` ще раз.

        УВАГА: точна поведінка `as_node` (продовжує з наступного вузла після
        вказаного, чи повторно виконує сам вузол) залежить від версії
        `langgraph` — перевірити перед першим реальним використанням.
        """
        values = self._downstream_clear_values(target_step) if clear_downstream else {}
        config = self._config(case_id)
        self._graph.update_state(config, values, as_node=target_step.value)
        return self._graph.invoke(None, config=config)

    def _downstream_clear_values(self, target_step: AgentStep) -> dict:
        """Які поля стають недійсними при поверненні на той чи інший крок.

        Точка розширення: додавати нові гілки тут при появі нових кроків/полів
        стану (`CaseGraphState`).
        """
        if target_step in (AgentStep.PARSE_QUERY, AgentStep.SEARCH_ANALOGS):
            return {
                "candidate_analogs": [],
                "confirmed_analogs": [],
                "selected_template_id": None,
                "calculation": None,
                "report": None,
            }
        if target_step in (AgentStep.SELECT_TEMPLATE, AgentStep.AWAIT_TEMPLATE_CONFIRMATION):
            return {"selected_template_id": None, "calculation": None, "report": None}
        if target_step == AgentStep.CALCULATE:
            return {"calculation": None, "report": None}
        return {}
