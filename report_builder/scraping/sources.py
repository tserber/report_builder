"""Джерела ринкових оголошень (план, Етап 4: "Ринкові оголошення зі скрапінгу").

Аналоги беруться ЛИШЕ зі свіжих ринкових оголошень, актуальних на дату
оцінки — старі звіти джерелом аналогів не є (Рішення, вже ухвалені, план).
Кожен сайт — окрема реалізація `ListingSource`, щоб збій одного скрапера
(зміна верстки, блокування) не зачіпав решту (план, розділ "Ризики: Скрапінг").
"""
from __future__ import annotations

from datetime import date
from typing import Protocol

from report_builder.core.schemas import RawListing


class ListingSource(Protocol):
    """Інтерфейс одного джерела оголошень (один сайт нерухомості)."""

    site_name: str

    def fetch_listings(self, since: date) -> list[RawListing]:
        """Повертає оголошення, опубліковані не раніше за `since`."""
        ...


class PlaywrightListingSource:
    """Базова реалізація через Playwright (план: "Скрапер (Playwright або
    httpx)"). Конкретні сайти — підкласи з власним парсингом верстки.

    ПЕРЕД підключенням будь-якого реального сайту — перевірити його умови
    використання (`scraping.terms_of_use.is_scraping_allowed`); якщо заборонено
    або немає явного дозволу — не вмикати джерело.
    """

    site_name = "generic_playwright_source"

    def __init__(self, base_url: str) -> None:
        self._base_url = base_url

    def fetch_listings(self, since: date) -> list[RawListing]:
        raise NotImplementedError(
            f"Playwright-скрапінг для {self.site_name} ({self._base_url}) ще не "
            "реалізований — верстка сайту і селектори мають бути прописані в "
            "конкретному підкласі перед увімкненням цього джерела."
        )


class HttpxListingSource:
    """Альтернативна реалізація через прямі HTTP-запити (httpx), коли сайт
    віддає дані без потреби в headless-браузері (напр. є публічне API/фід)."""

    site_name = "generic_httpx_source"

    def __init__(self, base_url: str) -> None:
        self._base_url = base_url

    def fetch_listings(self, since: date) -> list[RawListing]:
        raise NotImplementedError(
            f"HTTP-скрапінг для {self.site_name} ({self._base_url}) ще не реалізований."
        )
