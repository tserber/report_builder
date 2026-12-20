"""Бібліотека типових розділів зі старих звітів (план, "Роль архіву старих
звітів"): опис району, методологія, юридичні розділи, припущення й обмеження.
З них агент пише нові розділи (`reporting.word_builder.ReportTextGenerator`).
"""
from __future__ import annotations

import enum

from report_builder.storage.repository import ArchiveRepository


class TypicalSectionType(str, enum.Enum):
    DISTRICT_DESCRIPTION = "district_description"
    METHODOLOGY = "methodology"
    LEGAL = "legal"
    ASSUMPTIONS_AND_LIMITATIONS = "assumptions_and_limitations"


class TypicalSectionLibrary:
    """Читає/наповнює бібліотеку типових розділів через `ArchiveRepository`."""

    def __init__(self, repository: ArchiveRepository | None = None) -> None:
        self._repository = repository or ArchiveRepository()

    def get_examples(self, section_type: TypicalSectionType) -> list[str]:
        return self._repository.list_typical_sections(section_type.value)

    def ingest_from_old_report(self, report_path: str) -> None:
        """Точка розширення: розібрати старий звіт (Docling, як і в
        `parsing`) і виокремити з нього типові розділи за `TypicalSectionType`
        для заповнення бібліотеки. Це ручний/напівручний процес курації
        архіву, не частина автоматичного пайплайну обробки нових справ.
        """
        raise NotImplementedError(
            f"Розбір старого звіту {report_path} на типові розділи ще не реалізований."
        )
