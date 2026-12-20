"""FastAPI — єдина точка входу для бота і майбутнього веб/Streamlit інтерфейсу.

Замінює старий app.py (260-рядковий RAG з /ingest і /query). Жоден модуль не
викликається з bot.py напряму — лише через ці ендпоінти.
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

from report_builder.agent.graph import AgentStep, CaseAgentState, ValuationAgent
from report_builder.core.exceptions import DuplicateDocumentError, ReportBuilderError
from report_builder.ingestion.service import IngestionService

app = FastAPI(title="Report Builder — асистент оцінювача")

_ingestion_service = IngestionService()
_agent = ValuationAgent()

# Стан справ, що проходять агента, в пам'яті процесу.
# TODO: винести в storage/Redis разом із реальним LangGraph checkpointer
# (report_builder/agent/CONTEXT.md) — зараз це блокер для масштабування за межі
# одного процесу/воркера.
_case_states: dict[str, CaseAgentState] = {}


@app.post("/cases/{case_label}/documents")
async def upload_document(case_label: str, file: UploadFile) -> dict:
    """Крок 1 плану: оцінювач перетягує файли справи."""
    raise NotImplementedError(
        "Збереження UploadFile у тимчасовий файл і виклик "
        "IngestionService.ingest_file ще не підключені (потребує асинхронного "
        "запису на диск і обробки DuplicateDocumentError як 409)."
    )


@app.post("/cases/{case_id}/query")
async def start_query(case_id: str, free_text_query: str) -> dict:
    """Крок агента: розбір запиту, пошук аналогів, пауза на підтвердження."""
    raise NotImplementedError(
        "Ініціалізація CaseAgentState (потрібні record і placeholder_map зі "
        "storage за case_id) і виклик ValuationAgent.advance ще не підключені."
    )


@app.post("/cases/{case_id}/confirm-analogs")
async def confirm_analogs(case_id: str, confirmed_analog_ids: list[str]) -> dict:
    """Крок 6 плану: оцінювач прибирає зайві аналоги або додає свої."""
    state = _case_states.get(case_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Справу не знайдено або сесію агента завершено")
    raise NotImplementedError(
        "Фільтрація state.candidate_analogs за confirmed_analog_ids і виклик "
        "agent.confirm_analogs ще не реалізовані."
    )


@app.post("/cases/{case_id}/rerun-step")
async def rerun_step(case_id: str, target_step: AgentStep) -> dict:
    """Точка розширення: оцінювач править щось раніше в справі (напр. поле
    площі) і хоче повторно пройти крок (напр. пошук аналогів), не створюючи
    нову справу. Викликає ValuationAgent.goto_step, а не advance — це не
    рекурсія, а явний відкат стану (див. report_builder/agent/graph.py)."""
    state = _case_states.get(case_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Справу не знайдено або сесію агента завершено")
    raise NotImplementedError(
        f"Виклик _agent.goto_step(state, {target_step!r}) і повернення оновленого "
        "стану клієнту ще не підключені."
    )


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.exception_handler(ReportBuilderError)
async def report_builder_error_handler(_request: Request, exc: ReportBuilderError) -> JSONResponse:
    status_code = 409 if isinstance(exc, DuplicateDocumentError) else 422
    return JSONResponse(status_code=status_code, content={"detail": str(exc)})
