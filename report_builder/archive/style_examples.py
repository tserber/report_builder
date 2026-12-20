"""Стиль компанії: кілька найкращих звітів як приклади структури й мови
(план, "Роль архіву старих звітів"). Використовується для few-shot прикладів
у промпті генерації тексту звіту.
"""
from __future__ import annotations

from report_builder.storage.repository import ArchiveRepository


class StyleExampleRepository:
    """Тонка обгортка над `ArchiveRepository` для прикладів стилю."""

    def __init__(self, repository: ArchiveRepository | None = None) -> None:
        self._repository = repository or ArchiveRepository()

    def get_examples(self, limit: int = 3) -> list[str]:
        return self._repository.list_style_examples(limit=limit)

    def add_example(self, text: str, source_report_reference: str, rating_note: str | None = None) -> None:
        """Курування вручну: хтось (оцінювач/автор проєкту) обирає кращі
        звіти й додає їх сюди через цей метод — немає автоматичного відбору
        "найкращих" звітів."""
        self._repository.save_style_example(text, source_report_reference, rating_note)
