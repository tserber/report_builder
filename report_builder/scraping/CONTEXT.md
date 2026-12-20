# report_builder/scraping — контекст для агента

Новий модуль (додано за рев'ю плану впровадження, 20.12.2026), закриває
прогалину "Модуль скрапінгу ринкових аналогів" з Етапу 4. Аналоги мають
братися ЛИШЕ зі свіжих ринкових оголошень, актуальних на дату оцінки — старі
звіти джерелом аналогів не є (ухвалене рішення з плану).

- `sources.py` — `ListingSource` (Protocol): `site_name`, `fetch_listings(since)
  -> list[RawListing]`. `PlaywrightListingSource`/`HttpxListingSource` — базові
  реалізації-заглушки під конкретні сайти (кожен сайт — окремий підклас зі
  своїми селекторами/парсингом верстки).
- `terms_of_use.py` — `is_scraping_allowed(site_name)`: **fail-closed** реєстр
  — сайт без явного запису `register_decision(...)` вважається забороненим.
  Жодне джерело не можна увімкнути без ручної перевірки умов використання
  (план, Ризики: "Скрапінг. Умови використання сайтів і блокування").
- `normalizer.py` — `ListingNormalizer.normalize(raw, listing_id) ->
  ValuationRecord` з `AnalogSource.MARKET_LISTING`. **Відома недосконалість**:
  перевикористовує `ValuationRecord.case_id` для синтетичного ідентифікатора
  оголошення (`listing:<site>:<id>`), бо поле case_id в контракті обов'язкове,
  хоча оголошення не належить жодній справі — див. докладний коментар у
  файлі; можливо, згодом варто завести окрему модель без `case_id`.
- `pipeline.py` — `ScrapingPipeline.run(since) -> int`: проганяє всі джерела,
  падіння одного сайту (мережа, зміна верстки) логується й НЕ зупиняє інші
  (план: "Окремий модуль, щоб збій не зачіпав ядро"). `_store` (запис у
  Qdrant) — `NotImplementedError`.

## Залежності
Залежить від `core` (schemas). Майбутнє (ще не підключено): `storage.vector_store`
для запису, `search.hybrid_search.OllamaQueryEmbedder` для ембедінгу опису
оголошення. Результат (`ValuationRecord` з `AnalogSource.MARKET_LISTING`)
споживається `search` при пошуку аналогів.

## Нереалізовано / TODO
- Жодного реального сайту-джерела не підключено — `PlaywrightListingSource`/
  `HttpxListingSource` навмисно абстрактні заглушки.
- `_REVIEWED_SITES` у `terms_of_use.py` порожній — жоден сайт юридично не
  перевірений; це свідомий блокер, а не недогляд.
- `ListingNormalizer._site_specific_mapping` — мапінг сирих полів кожного
  сайту ще не написаний (залежить від конкретного сайту).
- `ScrapingPipeline._store` — ембедінг + запис у Qdrant ще не реалізовані.
- Немає періодичного запуску (Celery beat/cron) — `ScrapingPipeline.run`
  викликається вручну/нізвідки, точка підключення ще не визначена.

**Увага:** при підключенні реального сайту чи зміні контракту `RawListing`
(core/schemas.py) онови цей CONTEXT.md у тому ж коміті.
