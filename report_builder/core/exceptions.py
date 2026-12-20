"""Спільні винятки. Модулі кидають ці типи, а не загальні Exception/ValueError,
щоб API/агент могли мапити їх у зрозумілі відповіді для оцінювача."""
from __future__ import annotations


class ReportBuilderError(Exception):
    """Базовий виняток проєкту."""


class DuplicateDocumentError(ReportBuilderError):
    """Файл із таким sha256 вже є в реєстрі (ingestion)."""


class ParsingError(ReportBuilderError):
    """Docling не зміг розібрати документ."""


class ClassificationUncertainError(ReportBuilderError):
    """Впевненість класифікації нижче порогу — файл іде на ручну перевірку."""


class AnonymizationLeakSuspectedError(ReportBuilderError):
    """Контролер (Qwen) підозрює залишок чутливих даних у тексті."""


class InsufficientAnalogsError(ReportBuilderError):
    """Знайдено менше analogs, ніж min_analogs_required."""


class TemplateFieldMismatchError(ReportBuilderError):
    """У Excel-шаблоні немає іменованої клітинки, очікуваної Python-кодом."""


class CalculationIntegrityError(ReportBuilderError):
    """Перерахунок LibreOffice headless розійшовся зі значенням з Excel."""
