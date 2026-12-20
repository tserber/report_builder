"""FastAPI — єдина точка входу для бота і майбутнього веб/Streamlit інтерфейсу.

Замінює старий app.py (260-рядковий RAG з /ingest і /query). Жоден модуль не
викликається з bot.py напряму — лише через ці ендпоінти.
"""
from __future__ import annotations

from fastapi import FastAPI, Request, UploadFile
from fastapi.responses import JSONResponse

from report_builder.agent.graph import AgentStep, ValuationAgent
from report_builder.core.exceptions import DuplicateDocumentError, ReportBuilderError
from report_builder.ingestion.service import IngestionService

app = FastAPI(title="Report Builder — асистент оцінювача")

_ingestion_service = IngestionService()
# ValuationAgent сам тримає стан справ через LangGraph checkpointer
# (MemorySaver зараз — у пам'яті цього процесу; TODO Postgres-backed
# checkpointer перед масштабуванням на кілька воркерів, див.
# report_builder/agent/CONTEXT.md). Окремого _case_states тут більше не
# потрібно — ключ стану це сам case_id (thread_id для LangGraph).
_agent = ValuationAgent()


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
    """Крок агента: розбір запиту, пошук аналогів, пауза на підтвердження
    (interrupt() всередині ValuationAgent._await_analog_confirmation)."""
    raise NotImplementedError(
        "Побудова build_initial_state(case_id, free_text_query, record, "
        "placeholder_map) з полями/плейсхолдерами зі storage і виклик "
        "_agent.start(...) ще не підключені."
    )


@app.post("/cases/{case_id}/confirm-analogs")
async def confirm_analogs(case_id: str, confirmed_analog_ids: list[str]) -> dict:
    """Крок 6 плану: оцінювач прибирає зайві аналоги або додає свої.

    Продовжує граф через `ValuationAgent.confirm_analogs` (обгортка над
    `resume`/`Command(resume=...)` LangGraph) — не рекурсивний виклик, а
    продовження з того самого checkpoint-а, на якому зупинився `interrupt()`.
    """
    raise NotImplementedError(
        "Фільтрація candidate_analogs поточного стану (через _agent.get_state) "
        "за confirmed_analog_ids і виклик _agent.confirm_analogs(case_id, ...) "
        "ще не реалізовані."
    )


@app.post("/cases/{case_id}/rerun-step")
async def rerun_step(case_id: str, target_step: AgentStep) -> dict:
    """Точка розширення: оцінювач править щось раніше в справі (напр. поле
    площі) і хоче повторно пройти крок (напр. пошук аналогів), не створюючи
    нову справу. Викликає ValuationAgent.goto_step — явний відкат checkpoint-а,
    не рекурсія (див. report_builder/agent/graph.py)."""
    raise NotImplementedError(
        f"Виклик _agent.goto_step({case_id!r}, {target_step!r}) і повернення "
        "оновленого стану клієнту ще не підключені."
    )


@app.get("/cases/{case_id}/state")
async def get_case_state(case_id: str) -> dict:
    """Точка розширення: показати оцінювачу, на якому кроці зараз справа
    (напр. щоб веб-інтерфейс намалював прогрес). Обгортка над
    `ValuationAgent.get_state`."""
    raise NotImplementedError("Серіалізація _agent.get_state(case_id) у відповідь ще не реалізована.")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.exception_handler(ReportBuilderError)
async def report_builder_error_handler(_request: Request, exc: ReportBuilderError) -> JSONResponse:
    status_code = 409 if isinstance(exc, DuplicateDocumentError) else 422
    return JSONResponse(status_code=status_code, content={"detail": str(exc)})
