"""Класифікація типу документа малою локальною моделлю (Ollama) через Pydantic.

Відповідь завжди відповідає фіксованому enum DocumentType — модель не може
"вигадати" новий тип, бо структурований вивід валідується Pydantic-схемою.
Невпевнені файли (confidence < threshold) позначаються needs_manual_review.
"""
from __future__ import annotations

from report_builder.core.config import get_settings
from report_builder.core.schemas import DocumentClassification, DocumentType, ParsedDocument


class _ClassifierOutput:
    """Проміжна схема структурованого виводу моделі (до перетворення в контракт)."""

    document_type: DocumentType
    confidence: float


class DocumentClassifier:
    """Обгортка над локальною моделлю Ollama для класифікації типу документа."""

    def __init__(self, model_name: str | None = None) -> None:
        settings = get_settings()
        self._model_name = model_name or settings.classification_model
        self._confidence_threshold = settings.classification_confidence_threshold

    def classify(self, parsed: ParsedDocument, original_filename: str) -> DocumentClassification:
        prompt_context = self._build_prompt_context(parsed, original_filename)
        raw_output = self._call_model(prompt_context)
        needs_review = raw_output.confidence < self._confidence_threshold
        return DocumentClassification(
            document_id=parsed.document_id,
            document_type=raw_output.document_type,
            confidence=raw_output.confidence,
            needs_manual_review=needs_review,
        )

    def _build_prompt_context(self, parsed: ParsedDocument, original_filename: str) -> str:
        """Бере назву файлу й перші сторінки (не весь документ) для класифікації."""
        first_pages_text = " ".join(
            block.text for block in parsed.blocks if block.page_number <= 2
        )
        return f"Назва файлу: {original_filename}\nПерші сторінки:\n{first_pages_text}"

    def _call_model(self, prompt_context: str) -> _ClassifierOutput:
        """Викликає Ollama зі структурованим виводом (Pydantic schema -> JSON mode).

        Точка розширення: реальний HTTP-виклик до self._model_name через
        ollama-python або httpx, з форматом response_format=DocumentType-enum.
        Список типів складається після прогону сотні реальних файлів (план,
        Етап 1) — тут лише інтерфейс виклику.
        """
        raise NotImplementedError(
            f"Виклик локальної моделі {self._model_name} через Ollama ще не реалізований."
        )
