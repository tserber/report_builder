"""Агент на LangGraph: розбір запиту, пошук, паузи на підтвердження
(аналоги, шаблон), розрахунок, звіт. Стан зберігається, можна продовжити пізніше.

`agent` не знає внутрішньої реалізації `search`/`calculation`/`reporting` —
тільки їхні публічні класи й контракти з `core.schemas` (Інтерфейс 3.8-3.10).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from ragdoll.calculation.excel_writer import ExcelTemplateWriter
from ragdoll.core.schemas import (
    AnalogSearchResult,
    CalculationRequest,
    CalculationResult,
    PlaceholderMap,
    ReportRequest,
    ReportResult,
    ValuationRecord,
)
from ragdoll.reporting.word_builder import WordReportBuilder
from ragdoll.search.hybrid_search import HybridAnalogSearch
from ragdoll.search.query_parser import QueryToFilterParser


class AgentStep(str, Enum):
    PARSE_QUERY = "parse_query"
    SEARCH_ANALOGS = "search_analogs"
    AWAIT_ANALOG_CONFIRMATION = "await_analog_confirmation"
    SELECT_TEMPLATE = "select_template"
    AWAIT_TEMPLATE_CONFIRMATION = "await_template_confirmation"
    CALCULATE = "calculate"
    GENERATE_REPORT = "generate_report"
    DONE = "done"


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
    candidate_analogs: list[AnalogSearchResult] = field(default_factory=list)
    confirmed_analogs: list[AnalogSearchResult] = field(default_factory=list)
    selected_template_id: Optional[str] = None
    calculation: Optional[CalculationResult] = None
    report: Optional[ReportResult] = None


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
    ) -> None:
        self._query_parser = query_parser or QueryToFilterParser()
        self._search = search or HybridAnalogSearch()
        self._excel_writer = excel_writer or ExcelTemplateWriter()
        self._word_builder = word_builder or WordReportBuilder()

    def advance(self, state: CaseAgentState) -> CaseAgentState:
        """Виконує один крок графа і зупиняється, якщо потрібне підтвердження людини."""
        if state.current_step == AgentStep.PARSE_QUERY:
            return self._parse_query(state)
        if state.current_step == AgentStep.SEARCH_ANALOGS:
            return self._search_analogs(state)
        if state.current_step == AgentStep.AWAIT_ANALOG_CONFIRMATION:
            raise RuntimeError(
                "Агент зупинений на підтвердженні аналогів — "
                "виклич confirm_analogs() перед advance()."
            )
        if state.current_step == AgentStep.SELECT_TEMPLATE:
            return self._select_template(state)
        if state.current_step == AgentStep.AWAIT_TEMPLATE_CONFIRMATION:
            raise RuntimeError(
                "Агент зупинений на підтвердженні шаблону — "
                "виклич confirm_template() перед advance()."
            )
        if state.current_step == AgentStep.CALCULATE:
            return self._calculate(state)
        if state.current_step == AgentStep.GENERATE_REPORT:
            return self._generate_report(state)
        return state

    def _parse_query(self, state: CaseAgentState) -> CaseAgentState:
        query = self._query_parser.parse(state.case_id, state.free_text_query)
        state.candidate_analogs = []  # заповнюється на наступному кроці
        state.current_step = AgentStep.SEARCH_ANALOGS
        state._pending_query = query  # type: ignore[attr-defined]
        return state

    def _search_analogs(self, state: CaseAgentState) -> CaseAgentState:
        query = getattr(state, "_pending_query")
        state.candidate_analogs = self._search.find_analogs(query)
        state.current_step = AgentStep.AWAIT_ANALOG_CONFIRMATION
        return state

    def confirm_analogs(self, state: CaseAgentState, confirmed: list[AnalogSearchResult]) -> CaseAgentState:
        """Людина прибрала зайве/додала свої аналоги (план, крок 6)."""
        state.confirmed_analogs = confirmed
        state.current_step = AgentStep.SELECT_TEMPLATE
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
        state.current_step = AgentStep.GENERATE_REPORT
        return state

    def _generate_report(self, state: CaseAgentState) -> CaseAgentState:
        request = ReportRequest(
            case_id=state.case_id,
            calculation=state.calculation,  # type: ignore[arg-type]
            record=state.record,
            confirmed_analogs=state.confirmed_analogs,
            placeholder_map=state.placeholder_map,
        )
        state.report = self._word_builder.build(request)
        state.current_step = AgentStep.DONE
        return state
