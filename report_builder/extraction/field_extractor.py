"""Витягування полів об'єкта хмарною моделлю над знеособленим текстом.

Єдине місце проєкту, де знеособлений текст іде до зовнішнього API
(Groq/Claude/GPT). Порожнє поле краще за вигадане (правило 2 з плану):
структурований вивід через Pydantic-схему ValuationRecord, без fallback-
вигадування значень.
"""
from __future__ import annotations

from report_builder.core.config import get_settings
from report_builder.core.schemas import AnonymizedText, ValuationField, ValuationRecord


class CloudFieldExtractor:
    """Викликає сильну хмарну модель для structured output ValuationRecord.

    NDA (план, розділ "NDA"): перед використанням перевірити договори з
    клієнтами. Якщо заборонено — підмінити цю реалізацію на локальну модель
    без зміни інтерфейсу `extract`.
    """

    def __init__(self, model_name: str | None = None) -> None:
        settings = get_settings()
        self._model_name = model_name or settings.cloud_extraction_model
        self._provider = settings.cloud_provider

    def extract(self, case_id: str, anonymized_texts: list[AnonymizedText]) -> ValuationRecord:
        combined_text = "\n\n".join(t.text_with_placeholders for t in anonymized_texts)
        raw_fields = self._call_model(combined_text)
        return self._to_valuation_record(case_id, raw_fields, anonymized_texts)

    def _call_model(self, combined_text: str) -> dict[str, dict]:
        """Точка розширення: виклик provider API (Groq/Anthropic/OpenAI) зі
        structured output / LlamaIndex structured output або LlamaExtract.

        Контракт результату: {field_name: {"value": ..., "source_document_id":
        ..., "source_page": ...}} — порожні поля мають value=None, модель НЕ
        повинна повертати вигадане значення замість None.
        """
        raise NotImplementedError(
            f"Виклик хмарної моделі {self._model_name} (провайдер {self._provider}) "
            "для structured extraction ще не реалізований."
        )

    def _to_valuation_record(
        self, case_id: str, raw_fields: dict[str, dict], anonymized_texts: list[AnonymizedText]
    ) -> ValuationRecord:
        record = ValuationRecord(case_id=case_id)
        for field_name, field_data in raw_fields.items():
            if not hasattr(record, field_name):
                continue
            setattr(
                record,
                field_name,
                ValuationField(
                    value=field_data.get("value"),
                    source_document_id=field_data.get("source_document_id"),
                    source_page=field_data.get("source_page"),
                ),
            )
        return record
