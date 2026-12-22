"""Збирання Word-звіту (docxtpl): плейсхолдери замінюються назад реальними
даними, правила звіряють цифри в тексті й таблицях.

Навмисно плейсхолдер: реальні .docx-шаблони з полями Jinja ще не надані
(залежить від архіву старих звітів компанії — "Бібліотека типових розділів").
Інтерфейс (`build`) уже зафіксований для `agent`.
"""
from __future__ import annotations

from report_builder.core.config import get_settings
from report_builder.core.schemas import ReportRequest, ReportResult
from report_builder.core.versioning import (
    PromptVersion,
    WordTemplateVersion,
    prompt_registry,
    word_template_registry,
)

_PROMPT_NAME = "reporting.section_text"
_TEMPLATE_NAME = "reporting.default_word_template"

# Версія v1 промпту генерації тексту розділів. Реальний текст буде залежати
# від бібліотеки типових розділів (report_builder.archive) і прикладів стилю
# — тут лише структура промпту, конкретне наповнення підставляється в
# ReportTextGenerator.generate_sections (ще NotImplementedError).
prompt_registry.register(
    PromptVersion(
        name=_PROMPT_NAME,
        version="v1",
        template=(
            "Напиши розділ звіту оцінки '{section_name}' у стилі компанії "
            "(приклади стилю і типовий розділ нижче), використовуючи ЛИШЕ "
            "подані поля справи й результат з Excel. Цифри бери буквально з "
            "полів/розрахунку, нічого не додумуй. Імена/адреси в тексті — "
            "це плейсхолдери (ОСОБА_N/АДРЕСА_N), лишай їх як є, не заміняй.\n\n"
            "Приклад типового розділу:\n{typical_section_example}\n\n"
            "Приклад стилю компанії:\n{style_example}\n\n"
            "Поля справи:\n{fields}\n\nРезультат розрахунку:\n{calculation}"
        ),
        notes="Початкова структура промпту; конкретні джерела (archive-"
        "бібліотека/приклади стилю) ще не підключені до ReportTextGenerator.",
    )
)
# Шаблон .docx ще не існує (план, відкрите питання про реальні шаблони) —
# версія реєструється заздалегідь з file_path=None, щоб ReportResult.
# word_template_version мав що показати, щойно build() запрацює.
word_template_registry.register(
    WordTemplateVersion(
        name=_TEMPLATE_NAME,
        version="v1",
        file_path=None,
        notes="Очікує реального .docx-шаблону компанії з полями Jinja (docxtpl).",
    )
)


class ReportTextGenerator:
    """Модель пише розділи звіту на основі бібліотеки типових розділів компанії,
    полів справи й результату з Excel. Хмарний виклик, працює з плейсхолдерами
    (не з реальними даними) — підстановка реальних значень відбувається пізніше.
    """

    def __init__(self, model_name: str | None = None, prompt_version: str | None = None) -> None:
        settings = get_settings()
        self._model_name = model_name or settings.cloud_report_text_model
        self._prompt_version = prompt_version

    @property
    def model_name(self) -> str:
        return self._model_name

    def resolve_prompt_version(self) -> str:
        return prompt_registry.get(_PROMPT_NAME, self._prompt_version).version

    def generate_sections(self, request: ReportRequest) -> dict[str, str]:
        raise NotImplementedError(
            "Генерація тексту розділів звіту хмарною моделлю ще не реалізована "
            "(потребує report_builder.archive для прикладів типових розділів/стилю)."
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
        template_version: str | None = None,
    ) -> None:
        self._text_generator = text_generator or ReportTextGenerator()
        self._restorer = restorer or PlaceholderRestorer()
        self._checker = checker or ConsistencyChecker()
        self._template_version = template_version

    def build(self, request: ReportRequest) -> ReportResult:
        prompt_version = self._text_generator.resolve_prompt_version()
        template_version = word_template_registry.get(_TEMPLATE_NAME, self._template_version).version

        sections_with_placeholders = self._text_generator.generate_sections(request)
        restored_sections = {
            name: self._restorer.restore(text, request.placeholder_map)
            for name, text in sections_with_placeholders.items()
        }
        docx_path = self._render_docx(request, restored_sections)
        self._checker.check(docx_path, request)
        return ReportResult(
            case_id=request.case_id,
            docx_path=docx_path,
            report_model_name=self._text_generator.model_name,
            report_prompt_version=prompt_version,
            word_template_version=template_version,
        )

    def _render_docx(self, request: ReportRequest, sections: dict[str, str]) -> str:
        """Точка розширення: docxtpl.DocxTemplate(template_path).render(sections)."""
        raise NotImplementedError(
            "Реєстр шляхів Word-шаблонів (template_path за template_id/версією "
            f"'{_TEMPLATE_NAME}') ще не заповнений реальним файлом."
        )
