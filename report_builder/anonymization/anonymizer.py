"""Знеособлення з поверненням: регулярки -> Presidio/NER -> Qwen-контролер.

Кожне значення замінюється плейсхолдером (ОСОБА_1, АДРЕСА_3), однакове
значення дає однаковий плейсхолдер по всій справі. Таблиця відповідностей
(PlaceholderMap) ніколи не покидає сервер — див. core.schemas.PlaceholderMap.
"""
from __future__ import annotations

import re

from report_builder.core.exceptions import AnonymizationLeakSuspectedError
from report_builder.core.schemas import (
    AnonymizationRequest,
    AnonymizedText,
    PlaceholderEntry,
    PlaceholderMap,
)

# Регулярки для чітких форматів українських ідентифікаторів.
_PATTERNS: dict[str, re.Pattern[str]] = {
    "EDRPOU": re.compile(r"\b\d{8}\b"),
    "IPN": re.compile(r"\b\d{10}\b"),
    "CADASTRAL_NUMBER": re.compile(r"\b\d{10}:\d{2}:\d{3}:\d{4}\b"),
    "PHONE": re.compile(r"\+?380\d{9}\b"),
}


class PlaceholderAllocator:
    """Видає однаковий плейсхолдер для однакового значення в межах справи."""

    def __init__(self) -> None:
        self._value_to_placeholder: dict[str, str] = {}
        self._counters: dict[str, int] = {}

    def allocate(self, entity_type: str, original_value: str) -> str:
        if original_value in self._value_to_placeholder:
            return self._value_to_placeholder[original_value]
        self._counters[entity_type] = self._counters.get(entity_type, 0) + 1
        placeholder = f"{entity_type}_{self._counters[entity_type]}"
        self._value_to_placeholder[original_value] = placeholder
        return placeholder

    def entries(self) -> list[PlaceholderEntry]:
        return [
            PlaceholderEntry(placeholder=placeholder, original_value=value, entity_type=placeholder.rsplit("_", 1)[0])
            for value, placeholder in self._value_to_placeholder.items()
        ]


class RegexAnonymizer:
    """Перший шар: regex на все з чіткою формою (ЄДРПОУ, ІПН, кадастр, телефони)."""

    def apply(self, text: str, allocator: PlaceholderAllocator) -> str:
        for entity_type, pattern in _PATTERNS.items():
            text = pattern.sub(lambda m: allocator.allocate(entity_type, m.group(0)), text)
        return text


class PresidioNerAnonymizer:
    """Другий шар: Presidio з NER-моделлю для імен і адрес (spaCy/GLiNER)."""

    def apply(self, text: str, allocator: PlaceholderAllocator) -> str:
        """Точка розширення: реальний виклик Presidio AnalyzerEngine + AnonymizerEngine.

        Потрібна багатомовна spaCy або GLiNER модель, завантажена окремо від
        цього коду (важка залежність, не тягнеться на кожен імпорт модуля).
        """
        raise NotImplementedError("Інтеграція Presidio + NER ще не реалізована.")


class QwenControllerAnonymizer:
    """Третій шар: локальний Qwen через Ollama перевіряє залишкові чутливі дані."""

    def check(self, text: str) -> bool:
        """Повертає True, якщо підозрює залишок даних, що видають людину/об'єкт.

        Точка розширення: виклик Ollama з промптом-контролером.
        """
        raise NotImplementedError("Qwen-контролер ще не реалізований.")


class Anonymizer:
    """Оркеструє три шари знеособлення для одного запиту (один документ справи)."""

    def __init__(
        self,
        regex_layer: RegexAnonymizer | None = None,
        ner_layer: PresidioNerAnonymizer | None = None,
        controller_layer: QwenControllerAnonymizer | None = None,
    ) -> None:
        self._regex_layer = regex_layer or RegexAnonymizer()
        self._ner_layer = ner_layer or PresidioNerAnonymizer()
        self._controller_layer = controller_layer or QwenControllerAnonymizer()

    def anonymize(
        self, request: AnonymizationRequest, allocator: PlaceholderAllocator
    ) -> AnonymizedText:
        full_text = "\n".join(block.text for block in request.blocks)

        text = self._regex_layer.apply(full_text, allocator)
        text = self._ner_layer.apply(text, allocator)

        leak_suspected = self._controller_layer.check(text)
        if leak_suspected:
            raise AnonymizationLeakSuspectedError(
                f"Qwen-контролер підозрює залишок чутливих даних у document_id={request.document_id}"
            )

        return AnonymizedText(
            case_id=request.case_id,
            document_id=request.document_id,
            text_with_placeholders=text,
            residual_risk_flagged=False,
        )

    def build_placeholder_map(self, case_id: str, allocator: PlaceholderAllocator) -> PlaceholderMap:
        return PlaceholderMap(case_id=case_id, entries=allocator.entries())
