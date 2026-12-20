"""Оркеструє: джерела -> нормалізація -> запис у Qdrant з міткою "пропозиція"
(план, Етап 4). Окремий модуль від `ingestion`/`search`, щоб збій скрапінгу
ніколи не зачіпав обробку файлів справ чи сам пошук (план, "Ризики: Скрапінг.
Окремий модуль, щоб збій не зачіпав ядро").
"""
from __future__ import annotations

import logging
from datetime import date

from report_builder.scraping.normalizer import ListingNormalizer
from report_builder.scraping.sources import ListingSource
from report_builder.scraping.terms_of_use import is_scraping_allowed

logger = logging.getLogger("report_builder.scraping")


class ScrapingPipeline:
    """Запускається окремим періодичним завданням (Celery beat / cron —
    TODO), не частина синхронного шляху запиту оцінювача.
    """

    def __init__(self, sources: list[ListingSource], normalizer: ListingNormalizer | None = None) -> None:
        self._sources = sources
        self._normalizer = normalizer or ListingNormalizer()

    def run(self, since: date) -> int:
        """Повертає кількість успішно записаних оголошень. Падіння одного
        джерела (мережа, зміна верстки) логується й не зупиняє інші джерела.
        """
        stored_count = 0
        for source in self._sources:
            if not is_scraping_allowed(source.site_name):
                logger.warning("scraping_source_skipped_not_allowed", extra={"site": source.site_name})
                continue
            try:
                stored_count += self._run_source(source, since)
            except Exception:  # noqa: BLE001 - збій одного сайту не має валити інші
                logger.exception("scraping_source_failed", extra={"site": source.site_name})
        return stored_count

    def _run_source(self, source: ListingSource, since: date) -> int:
        raw_listings = source.fetch_listings(since)
        count = 0
        for index, raw in enumerate(raw_listings):
            record = self._normalizer.normalize(raw, listing_id=f"{since.isoformat()}-{index}")
            self._store(record)
            count += 1
        return count

    def _store(self, record) -> None:  # noqa: ANN001
        """Точка розширення: ембедінг опису оголошення (той самий
        `OllamaQueryEmbedder`-підхід, що й у `search.hybrid_search`) і
        `storage.vector_store.upsert_chunk` з payload, позначеним
        `AnalogSource.MARKET_LISTING`.
        """
        raise NotImplementedError(
            "Запис нормалізованого оголошення в Qdrant (ембедінг + upsert_chunk) "
            "ще не реалізований."
        )
