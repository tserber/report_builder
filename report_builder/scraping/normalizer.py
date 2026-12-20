"""Нормалізація сирих оголошень у ту саму схему полів, що й ValuationRecord
(план, Етап 4: "нормалізує в ту саму схему полів, кладе в окрему колекцію з
міткою «пропозиція»").
"""
from __future__ import annotations

from report_builder.core.schemas import AnalogSource, RawListing, ValuationField, ValuationRecord


class ListingNormalizer:
    """Перетворює `RawListing` (сире, специфічне для сайту) у `ValuationRecord`
    з `AnalogSource.MARKET_LISTING`.

    ВАЖЛИВО (відома недосконалість контракту): `ValuationRecord.case_id`
    вимагає значення, хоча ринкове оголошення не прив'язане до жодної
    конкретної справи оцінювача. Тут використовується синтетичний
    `case_id=f"listing:{source_site}:{listing_id}"`, щоб не ламати існуючий
    контракт `AnalogSearchResult.payload: ValuationRecord` — якщо це викличе
    проблеми при реальному підключенні, розглянути окрему модель
    `MarketListingRecord` без `case_id` замість перевикористання `ValuationRecord`.
    """

    def normalize(self, raw: RawListing, listing_id: str) -> ValuationRecord:
        record = ValuationRecord(case_id=f"listing:{raw.source_site}:{listing_id}")
        field_mapping = self._site_specific_mapping(raw)
        for field_name, value in field_mapping.items():
            if not hasattr(record, field_name):
                continue
            setattr(
                record,
                field_name,
                ValuationField(value=value, source_document_id=raw.url, source_page=None),
            )
        return record

    def _site_specific_mapping(self, raw: RawListing) -> dict:
        """Мапить `raw.raw_fields` (вільна структура конкретного сайту) на
        імена полів `ValuationRecord`. Точка розширення — кожен сайт матиме
        свою версію цього мапінгу (інша назва ключів, інші одиниці виміру).
        """
        raise NotImplementedError(
            f"Мапінг сирих полів сайту {raw.source_site} на ValuationRecord ще не реалізований."
        )

    @staticmethod
    def analog_source() -> AnalogSource:
        return AnalogSource.MARKET_LISTING
