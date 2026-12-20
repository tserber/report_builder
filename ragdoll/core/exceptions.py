"""Спільні винятки. Модулі кидають ці типи, а не загальні Exception/ValueError,
щоб API/агент могли мапити їх у зрозумілі відповіді для оцінювача."""
from __future__ import annotations


class RagdollError(Exception):
    """Базовий виняток проєкту."""


class DuplicateDocumentError(RagdollError):
    """Файл із таким sha256 вже є в реєстрі (ingestion)."""


class ParsingError(RagdollError):
    """Docling не зміг розібрати документ."""


class ClassificationUncertainError(RagdollError):
    """Впевненість класифікації нижче порогу — файл іде на ручну перевірку."""


class AnonymizationLeakSuspectedError(RagdollError):
    """Контролер (Qwen) підозрює залишок чутливих даних у тексті."""


class InsufficientAnalogsError(RagdollError):
    """Знайдено менше analogs, ніж min_analogs_required."""


class TemplateFieldMismatchError(RagdollError):
    """У Excel-шаблоні немає іменованої клітинки, очікуваної Python-кодом."""


class CalculationIntegrityError(RagdollError):
    """Перерахунок LibreOffice headless розійшовся зі значенням з Excel."""
