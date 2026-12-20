"""Реєстр умов використання сайтів-джерел (план, розділ "Ризики": "Скрапінг.
Умови використання сайтів і блокування").

Жодне джерело не вмикається автоматично — перед підключенням кожного сайту
хтось (людина) має вручну перевірити його умови використання і явно внести
сюди запис. Відсутність запису = заборонено за замовчуванням (fail-closed).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SiteTermsDecision:
    site_name: str
    scraping_allowed: bool
    reviewed_by: str
    note: str = ""


# Навмисно порожньо: жоден сайт ще не перевірений юристом/автором проєкту.
# Заповнювати лише після реальної перевірки конкретного сайту.
_REVIEWED_SITES: dict[str, SiteTermsDecision] = {}


def is_scraping_allowed(site_name: str) -> bool:
    """Fail-closed: сайт без явного запису вважається забороненим."""
    decision = _REVIEWED_SITES.get(site_name)
    return decision is not None and decision.scraping_allowed


def register_decision(decision: SiteTermsDecision) -> None:
    """Реєструє результат ручної перевірки умов використання сайту."""
    _REVIEWED_SITES[decision.site_name] = decision
