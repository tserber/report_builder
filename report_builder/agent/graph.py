"""Агент на LangGraph: розбір запиту, пошук, паузи на підтвердження
(аналоги, шаблон), розрахунок, звіт. Стан зберігається, можна продовжити пізніше.

`agent` не знає внутрішньої реалізації `search`/`calculation`/`reporting` —
тільки їхні публічні класи й контракти з `core.schemas` (Інтерфейс 3.8-3.10).

## Точки розширення (hook points)

Кожен основний крок має дві іменовані точки в `core.hooks.HookRegistry`:
`agent.before_<step>` і `agent.after_<step>`. Підписаний callback отримує і
повертає `CaseAgentState` — може додатково щось полічити, викликати зовнішній
сервіс, вставити дані в `state.custom_data`, або навіть перенаправити потік
через `state.current_step = ...` (тоді наступний `advance()` піде іншим
шляхом). Це і є механізм додаткового кроку/дії/видозміни без правок у
`ValuationAgent`: новий крок реєструється як callback, а не вшивається в
`if/elif`-ланцюжок нижче.

Повторне проходження кроку (НЕ рекурсія, а явний "відкат і повторний прохід")
— метод `ValuationAgent.goto_step`. Він не викликає сам себе, просто змінює
`state.current_step` і (за потреби) очищає залежні поля, після чого виклик
коду сам викликає `advance()` знову.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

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


class AgentStep(str, Enum):
    PARSE_QUERY = "parse_query"
    SEARCH_ANALOGS = "search_analogs"
    AWAIT_ANALOG_CONFIRMATION = "await_analog_confirmation"
    SELECT_TEMPLATE = "select_template"
    AWAIT_TEMPLATE_CONFIRMATION = "await_template_confirmation"
    CALCULATE = "calculate"
    GENERATE_REPORT = "generate_report"
    DONE = "done"

    # --- Явні "порожні" слоти для майбутніх обов'язкових кроків ---------
    # Нічого не роблять самі по собі (ValuationAgent._run_extra_slot —
    # no-op), але дають стабільну точку в послідовності кроків, куди можна
    # підключити новий крок через hook, не чіпаючи enum і не зсуваючи решту
    # кроків. Приклад застосування: "попередження про слабкі аналоги" чи
    # "чекліст відсутніх документів" з каталогу функцій (docs/ARCHITECTURE.md).
    EXTRA_AFTER_ANALOG_CONFIRMATION = "extra_after_analog_confirmation"
    EXTRA_AFTER_CALCULATION = "extra_after_calculation"


# Крок -> наступний крок за замовчуванням (лінійний порядок без явних пауз).
# Винесено окремо, щоб вставка нового кроку з enum вище не вимагала правок
# усередині advance() — досить додати тут один запис.
_DEFAULT_NEXT_STEP: dict[AgentStep, AgentStep] = {
    AgentStep.EXTRA_AFTER_ANALOG_CONFIRMATION: AgentStep.SELECT_TEMPLATE,
    AgentStep.EXTRA_AFTER_CALCULATION: AgentStep.GENERATE_REPORT,
}

# Кроки, з яких можна безпечно повторно пройти (goto_step) без ризику
# втратити ще не підтверджені людиною дані. Решта кроків (DONE, AWAIT_*)
# теж дозволені, але викликач має усвідомлювати побічні ефекти (план,
# Правило 4: аналоги і шаблон підтверджує людина, тож відкат після
# підтвердження — свідоме рішення оцінювача, не випадковість).
REWINDABLE_STEPS: frozenset[AgentStep] = frozenset(AgentStep)


@dataclass
class CaseAgentState:
    """Стан одного проходження агента по справі. Персистентність — TODO
    (LangGraph checkpointer), зараз лише dataclass у пам'яті процесу.
    """

    case_id: str
    free_text_query: str
    record: ValuationRecord
    placeholder_map: PlaceholderMap
    current_step: AgentStep = AgentStep.PARSE_QUERY
    pending_query: Optional[AnalogSearchQuery] = None
    candidate_analogs: list[AnalogSearchResult] = field(default_factory=list)
    confirmed_analogs: list[AnalogSearchResult] = field(default_factory=list)
    selected_template_id: Optional[str] = None
    calculation: Optional[CalculationResult] = None
    report: Optional[ReportResult] = None

    # Історія пройдених кроків (для goto_step і для діагностики/аудиту) —
    # НЕ стек викликів, просто лог; жодної рекурсії з цього не випливає.
    step_history: list[AgentStep] = field(default_factory=list)

    # Довільні дані, які можуть додати hook-и, не вимагаючи нового поля в
    # цьому dataclass (типова точка розширення для плагінів/додаткових
    # кроків). Приклад: {"weak_analogs_warning": True}.
    custom_data: dict[str, Any] = field(default_factory=dict)


class ValuationAgent:
    """Граф кроків з явними паузами на людину (interrupt-style).

    Реалізація навмисно без залежності від `langgraph.graph.StateGraph` у
    цьому каркасі — публічний інтерфейс (`advance`) стабільний і буде
    переведений на реальний LangGraph StateGraph/Checkpointer без зміни
    контракту для викликів з `api`.
    """

    def __init__(
        self,
        query_parser: QueryToFilterParser | None = None,
        search: HybridAnalogSearch | None = None,
        excel_writer: ExcelTemplateWriter | None = None,
        word_builder: WordReportBuilder | None = None,
        hooks: HookRegistry | None = None,
    ) -> None:
        self._query_parser = query_parser or QueryToFilterParser()
        self._search = search or HybridAnalogSearch()
        self._excel_writer = excel_writer or ExcelTemplateWriter()
        self._word_builder = word_builder or WordReportBuilder()
        # Публічний реєстр хуків — report_builder.api чи будь-який інший виклик
        # може робити agent.hooks.register("agent.after_search_analogs", fn)
        # ззовні, не успадковуючи ValuationAgent.
        self.hooks = hooks or HookRegistry()

    def advance(self, state: CaseAgentState) -> CaseAgentState:
        """Виконує один крок графа і зупиняється, якщо потрібне підтвердження людини."""
        step = state.current_step
        state.step_history.append(step)

        state = self.hooks.run(f"agent.before_{step.value}", state)

        state = self._dispatch(state, step)

        state = self.hooks.run(f"agent.after_{step.value}", state)
        return state

    def _dispatch(self, state: CaseAgentState, step: AgentStep) -> CaseAgentState:
        if step == AgentStep.PARSE_QUERY:
            return self._parse_query(state)
        if step == AgentStep.SEARCH_ANALOGS:
            return self._search_analogs(state)
        if step == AgentStep.AWAIT_ANALOG_CONFIRMATION:
            raise RuntimeError(
                "Агент зупинений на підтвердженні аналогів — "
                "виклич confirm_analogs() перед advance()."
            )
        if step == AgentStep.EXTRA_AFTER_ANALOG_CONFIRMATION:
            return self._run_extra_slot(state, step)
        if step == AgentStep.SELECT_TEMPLATE:
            return self._select_template(state)
        if step == AgentStep.AWAIT_TEMPLATE_CONFIRMATION:
            raise RuntimeError(
                "Агент зупинений на підтвердженні шаблону — "
                "виклич confirm_template() перед advance()."
            )
        if step == AgentStep.CALCULATE:
            return self._calculate(state)
        if step == AgentStep.EXTRA_AFTER_CALCULATION:
            return self._run_extra_slot(state, step)
        if step == AgentStep.GENERATE_REPORT:
            return self._generate_report(state)
        return state

    def _run_extra_slot(self, state: CaseAgentState, step: AgentStep) -> CaseAgentState:
        """No-op сам по собі: уся логіка підключається через
        `agent.before_<step>`/`agent.after_<step>` хуки (див. docstring модуля).
        Якщо жодного хука не зареєстровано — просто переходить до наступного
        кроку за `_DEFAULT_NEXT_STEP`.
        """
        state.current_step = _DEFAULT_NEXT_STEP[step]
        return state

    def _parse_query(self, state: CaseAgentState) -> CaseAgentState:
        query = self._query_parser.parse(state.case_id, state.free_text_query)
        state.candidate_analogs = []  # заповнюється на наступному кроці
        state.pending_query = query
        state.current_step = AgentStep.SEARCH_ANALOGS
        return state

    def _search_analogs(self, state: CaseAgentState) -> CaseAgentState:
        if state.pending_query is None:
            raise RuntimeError(
                "search_analogs викликано без pending_query — "
                "пройдіть PARSE_QUERY або встановіть state.pending_query вручну."
            )
        state.candidate_analogs = self._search.find_analogs(state.pending_query)
        state.current_step = AgentStep.AWAIT_ANALOG_CONFIRMATION
        return state

    def confirm_analogs(self, state: CaseAgentState, confirmed: list[AnalogSearchResult]) -> CaseAgentState:
        """Людина прибрала зайве/додала свої аналоги (план, крок 6)."""
        state.confirmed_analogs = confirmed
        state.current_step = AgentStep.EXTRA_AFTER_ANALOG_CONFIRMATION
        return state

    def _select_template(self, state: CaseAgentState) -> CaseAgentState:
        """Правила за типом об'єкта й метою обирають шаблон, людина підтверджує."""
        raise NotImplementedError(
            "Вибір Excel-шаблону за типом об'єкта й метою ще не реалізований "
            "(правила YAML — точка розширення)."
        )

    def confirm_template(self, state: CaseAgentState, template_id: str) -> CaseAgentState:
        state.selected_template_id = template_id
        state.current_step = AgentStep.CALCULATE
        return state

    def _calculate(self, state: CaseAgentState) -> CaseAgentState:
        request = CalculationRequest(
            case_id=state.case_id,
            template_id=state.selected_template_id or "",
            record=state.record,
            confirmed_analogs=state.confirmed_analogs,
        )
        state.calculation = self._excel_writer.fill_template(request)
        state.current_step = AgentStep.EXTRA_AFTER_CALCULATION
        return state

    def _generate_report(self, state: CaseAgentState) -> CaseAgentState:
        if state.calculation is None:
            raise RuntimeError("generate_report викликано без завершеного розрахунку.")
        request = ReportRequest(
            case_id=state.case_id,
            calculation=state.calculation,
            record=state.record,
            confirmed_analogs=state.confirmed_analogs,
            placeholder_map=state.placeholder_map,
        )
        state.report = self._word_builder.build(request)
        state.current_step = AgentStep.DONE
        return state

    # ------------------------------------------------------------------
    # Повторний прохід кроку ("відкат", без рекурсії)
    # ------------------------------------------------------------------

    def goto_step(
        self,
        state: CaseAgentState,
        target_step: AgentStep,
        *,
        clear_downstream: bool = True,
    ) -> CaseAgentState:
        """Явно повертає стан на вказаний крок для повторного проходу.

        Це НЕ рекурсивний виклик advance() — лише зміна `current_step` (і,
        якщо `clear_downstream=True`, очищення полів, порахованих ПІСЛЯ
        цільового кроку, щоб не лишити застарілі дані). Викликач (наприклад
        `api`, коли оцінювач тисне "redo") сам викликає `advance()` ще раз
        після цього методу.

        Приклад use case: оцінювач виправив поле площі вже після того, як
        аналоги були знайдені — `goto_step(state, AgentStep.SEARCH_ANALOGS)`
        змусить агента пошукати аналоги заново з оновленими полями.
        """
        if target_step not in REWINDABLE_STEPS:
            raise ValueError(f"Крок {target_step} позначений як недоступний для повторного проходу.")
        if clear_downstream:
            self._clear_fields_after(state, target_step)
        state.current_step = target_step
        return state

    def _clear_fields_after(self, state: CaseAgentState, target_step: AgentStep) -> None:
        """Точка розширення: тут задається, які поля стають "недійсними" при
        поверненні на той чи інший крок. Поки покриті лише найочевидніші
        випадки (повернення до пошуку аналогів чи до вибору шаблону) —
        додавати нові гілки сюди ж при появі нових кроків/полів стану.
        """
        if target_step in (AgentStep.PARSE_QUERY, AgentStep.SEARCH_ANALOGS):
            state.candidate_analogs = []
            state.confirmed_analogs = []
            state.selected_template_id = None
            state.calculation = None
            state.report = None
        elif target_step in (AgentStep.SELECT_TEMPLATE, AgentStep.AWAIT_TEMPLATE_CONFIRMATION):
            state.selected_template_id = None
            state.calculation = None
            state.report = None
        elif target_step == AgentStep.CALCULATE:
            state.calculation = None
            state.report = None
        # Інакше (напр. повернення на GENERATE_REPORT) — нічого очищати не треба.
