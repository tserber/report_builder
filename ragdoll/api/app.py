"""FastAPI — єдина точка входу для бота і майбутнього веб/Streamlit інтерфейсу.

Замінює старий app.py (260-рядковий RAG з /ingest і /query). Жоден модуль не
викликається з bot.py напряму — лише через ці ендпоінти.
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, UploadFile

from ragdoll.agent.graph import CaseAgentState, ValuationAgent
from ragdoll.core.exceptions import DuplicateDocumentError, RagdollError
from ragdoll.ingestion.service import IngestionService

app = FastAPI(title="Ragdoll — асистент оцінювача")

_ingestion_service = IngestionService()
_agent = ValuationAgent()

# Стан справ, що проходять агента, в пам'яті процесу.
# TODO: винести в storage/Redis разом із реальним LangGraph checkpointer
# (ragdoll/agent/CONTEXT.md) — зараз це блокер для масштабування за межі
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


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.exception_handler(RagdollError)
async def ragdoll_error_handler(_, exc: RagdollError) -> dict:  # noqa: ANN001
    status_code = 409 if isinstance(exc, DuplicateDocumentError) else 422
    raise HTTPException(status_code=status_code, detail=str(exc))
