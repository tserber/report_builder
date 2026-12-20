"""База справ зі старого архіву: потрібна для повторних об'єктів, коли
клієнт приходить з тим самим майном (план, "Роль архіву старих звітів").
Векторний пошук тут лише зверху — знайти схожий опис, НЕ повний RAG по
всьому тексту старих звітів, і НЕ джерело аналогів для розрахунку вартості.
"""
from __future__ import annotations

from report_builder.storage.repository import ArchiveRepository


class LegacyCaseIndex:
    """Пошук і реєстрація записів бази справ старого архіву."""

    def __init__(self, repository: ArchiveRepository | None = None) -> None:
        self._repository = repository or ArchiveRepository()

    def register_legacy_case(
        self,
        object_description: str,
        source_report_reference: str,
        address: str | None = None,
        object_type: str | None = None,
    ) -> None:
        self._repository.save_archived_case(
            object_description=object_description,
            source_report_reference=source_report_reference,
            address=address,
            object_type=object_type,
        )

    def find_by_address(self, address: str) -> list[str]:
        """Найпростіший варіант — точний збіг адреси. Див. TODO нижче для
        векторного пошуку за схожістю опису."""
        return self._repository.find_archived_cases_by_address(address)

    def find_similar_by_description(self, object_description: str) -> list[str]:
        """Точка розширення: векторний пошук "лише зверху" по описах справ
        архіву (окрема, менша Qdrant-колекція від `search.hybrid_search`,
        щоб не змішувати архівні описи з актуальними ринковими аналогами).
        """
        raise NotImplementedError(
            "Векторний пошук по описах архівних справ ще не реалізований."
        )
