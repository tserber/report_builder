"""Витягування полів об'єкта хмарною моделлю над знеособленим текстом.

Єдине місце проєкту, де знеособлений текст іде до зовнішнього API
(Groq/Claude/GPT). Порожнє поле краще за вигадане (правило 2 з плану):
структурований вивід через LlamaIndex `LLMTextCompletionProgram` над
Pydantic-схемою, без fallback-вигадування значень.
"""
from __future__ import annotations

from typing import Any, Optional

from llama_index.core.program import LLMTextCompletionProgram
from pydantic import BaseModel

from report_builder.core.config import get_settings
from report_builder.core.schemas import AnonymizedText, ValuationField, ValuationRecord
from report_builder.core.versioning import PromptVersion, prompt_registry

_PROMPT_NAME = "extraction.valuation_fields"

# Плоска Pydantic-схема для structured output LLM — навмисно без
# source_document_id/source_page (модель над одним суцільним текстом не може
# надійно вказати, з якого САМЕ документа взято значення; джерело
# підставляється окремо, див. TODO в CloudFieldExtractor._call_model).
# Імена полів мають збігатися з атрибутами ValuationRecord (без case_id).
class _ExtractedFieldsLLMOutput(BaseModel):
    object_type: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    area_sqm: Optional[float] = None
    floor: Optional[str] = None
    condition: Optional[str] = None
    year_built: Optional[int] = None
    valuation_date: Optional[str] = None
    purpose: Optional[str] = None
    method: Optional[str] = None
    value_amount: Optional[float] = None
    price_per_sqm: Optional[float] = None


# Версія v1 промпту structured extraction. Зміна тексту промпту = нова
# версія (v2, v3...), а не правка v1 на місці — інакше пропадає можливість
# відтворити, яким саме промптом були витягнуті поля старої справи
# (ValuationRecord.extraction_prompt_version).
prompt_registry.register(
    PromptVersion(
        name=_PROMPT_NAME,
        version="v1",
        template=(
            "Ти витягуєш поля об'єкта нерухомості зі знеособленого тексту "
            "звіту оцінки. Якщо поле не вказано в тексті явно — лиши його "
            "порожнім (null). НІКОЛИ не вигадуй і не добудовуй значення "
            "(напр. площу чи дату), яких немає в тексті буквально.\n\n"
            "Текст:\n{text}\n"
        ),
        notes="Початкова версія з плану (Етап 3, Правило 2: порожнє поле "
        "краще за вигадане).",
    )
)


class CloudFieldExtractor:
    """Викликає сильну хмарну модель через LlamaIndex для structured output
    `ValuationRecord`.

    NDA (план, розділ "NDA"): перед використанням перевірити договори з
    клієнтами. Якщо заборонено — підмінити `_build_llm` на локальний
    LlamaIndex LLM-клієнт (напр. `llama_index.llms.ollama.Ollama`) без зміни
    інтерфейсу `extract`.
    """

    def __init__(self, model_name: str | None = None, prompt_version: str | None = None) -> None:
        settings = get_settings()
        self._model_name = model_name or settings.cloud_extraction_model
        self._provider = settings.cloud_provider
        self._settings = settings
        self._llm: Any = None
        # None означає "взяти latest на момент виклику" — яка саме версія
        # фактично спрацювала, записується в результат (провенанс).
        self._prompt_version = prompt_version

    def extract(self, case_id: str, anonymized_texts: list[AnonymizedText]) -> ValuationRecord:
        prompt = prompt_registry.get(_PROMPT_NAME, self._prompt_version)
        combined_text = "\n\n".join(t.text_with_placeholders for t in anonymized_texts)
        raw_fields = self._call_model(combined_text, prompt.template)
        return self._to_valuation_record(case_id, raw_fields, prompt.version)

    def _get_llm(self) -> Any:
        if self._llm is None:
            self._llm = self._build_llm()
        return self._llm

    def _build_llm(self) -> Any:
        """Точка розширення: обрати LlamaIndex LLM-клієнт за `self._provider`
        (напр. `llama_index.llms.groq.Groq(model=self._model_name,
        api_key=self._settings.cloud_api_key)`) — конкретний клас/пакет
        (`llama-index-llms-groq` тощо) ще не доданий у requirements.txt, бо
        залежить від остаточного вибору провайдера (план, відкрите питання
        "Яку модель брати для продакшену").
        """
        raise NotImplementedError(
            f"Побудова LlamaIndex LLM-клієнта для провайдера {self._provider} "
            f"(модель {self._model_name}) ще не реалізована."
        )

    def _call_model(self, combined_text: str, prompt_template: str) -> dict[str, dict]:
        """Структурований виклик через `LLMTextCompletionProgram` — реальне
        використання LlamaIndex (раніше в проєкті був лише в requirements.txt).

        TODO: джерело (source_document_id/source_page) тут НЕ визначається —
        модель бачить один суцільний текст усіх документів справи. Щоб
        дотриматись Правила 3 ("кожна цифра має джерело"), потрібен окремий
        прохід: для кожного заповненого поля зробити точковий retrieval по
        чанках справи (через `search`), щоб знайти чанк-джерело значення.
        Поки що `source_document_id`/`source_page` завжди `None`.
        """
        llm = self._get_llm()
        program = LLMTextCompletionProgram.from_defaults(
            output_cls=_ExtractedFieldsLLMOutput,
            llm=llm,
            prompt_template_str=prompt_template,
        )
        output: _ExtractedFieldsLLMOutput = program(text=combined_text)
        return {
            field_name: {"value": value, "source_document_id": None, "source_page": None}
            for field_name, value in output.model_dump().items()
        }

    def _to_valuation_record(
        self, case_id: str, raw_fields: dict[str, dict], prompt_version: str
    ) -> ValuationRecord:
        record = ValuationRecord(
            case_id=case_id,
            extraction_model_name=self._model_name,
            extraction_prompt_version=prompt_version,
        )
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
