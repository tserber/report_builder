"""Розбір запиту оцінювача на поля для фільтра.

«трикімнатна, Оболонь, 70 м², для банку» -> AnalogSearchQuery.filters.
Той самий підхід, що й ValuationRecord (структурований вивід, Pydantic),
але застосований до вільного тексту запиту, а не до документа.
"""
from __future__ import annotations

from report_builder.core.schemas import AnalogSearchQuery, FieldFilter


class QueryToFilterParser:
    """Перетворює вільний текст запиту на структурований AnalogSearchQuery."""

    def parse(self, case_id: str, free_text_query: str) -> AnalogSearchQuery:
        filters = self._extract_filters(free_text_query)
        return AnalogSearchQuery(case_id=case_id, filters=filters, free_text=free_text_query)

    def _extract_filters(self, free_text_query: str) -> list[FieldFilter]:
        """Точка розширення: виклик малої моделі (той самий Pydantic-підхід, що
        й у classification) для витягування district/area/purpose з тексту."""
        raise NotImplementedError("Розбір запиту на поля ще не реалізований.")
