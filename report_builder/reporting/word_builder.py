"""Збирання Word-звіту (docxtpl): плейсхолдери замінюються назад реальними
даними, правила звіряють цифри в тексті й таблицях.

Навмисно плейсхолдер: реальні .docx-шаблони з полями Jinja ще не надані
(залежить від архіву старих звітів компанії — "Бібліотека типових розділів").
Інтерфейс (`build`) уже зафіксований для `agent`.
"""
from __future__ import annotations

from report_builder.core.schemas import ReportRequest, ReportResult


class ReportTextGenerator:
    """Модель пише розділи звіту на основі бібліотеки типових розділів компанії,
    полів справи й результату з Excel. Хмарний виклик, працює з плейсхолдерами
    (не з реальними даними) — підстановка реальних значень відбувається пізніше.
    """

    def generate_sections(self, request: ReportRequest) -> dict[str, str]:
        raise NotImplementedError(
            "Генерація тексту розділів звіту хмарною моделлю ще не реалізована."
        )


class PlaceholderRestorer:
    """Повертає реальні значення замість плейсхолдерів перед збиранням Word."""

    def restore(self, text: str, placeholder_map) -> str:  # noqa: ANN001
        for entry in placeholder_map.entries:
            text = text.replace(entry.placeholder, entry.original_value)
        return text


class ConsistencyChecker:
    """Звіряє цифри в тексті й таблицях (площа в тексті = площа в таблиці тощо)."""

    def check(self, docx_path: str, request: ReportRequest) -> list[str]:
        """Повертає список зауважень. Точка розширення — Етап "Перевірка звіту
        перед здачею" з каталогу функцій."""
        raise NotImplementedError("Перевірка узгодженості звіту ще не реалізована.")


class WordReportBuilder:
    """Оркеструє генерацію тексту -> зворотну підстановку -> збирання .docx."""

    def __init__(
        self,
        text_generator: ReportTextGenerator | None = None,
        restorer: PlaceholderRestorer | None = None,
        checker: ConsistencyChecker | None = None,
    ) -> None:
        self._text_generator = text_generator or ReportTextGenerator()
        self._restorer = restorer or PlaceholderRestorer()
        self._checker = checker or ConsistencyChecker()

    def build(self, request: ReportRequest) -> ReportResult:
        sections_with_placeholders = self._text_generator.generate_sections(request)
        restored_sections = {
            name: self._restorer.restore(text, request.placeholder_map)
            for name, text in sections_with_placeholders.items()
        }
        docx_path = self._render_docx(request, restored_sections)
        self._checker.check(docx_path, request)
        return ReportResult(case_id=request.case_id, docx_path=docx_path)

    def _render_docx(self, request: ReportRequest, sections: dict[str, str]) -> str:
        """Точка розширення: docxtpl.DocxTemplate(template_path).render(sections)."""
        raise NotImplementedError(
            "Реєстр Word-шаблонів (template_path за template_id) ще не заповнений."
        )
