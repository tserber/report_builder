"""Самі формули метрик (Етап 0) — чисті функції порівняння "очікуване vs
отримане", без залежності від пайплайна. На відміну від `harness.py`
(оркестрація: прогнати пайплайн на кожній справі), це реалізовано повністю й
не залежить від того, чи вже працюють `parsing`/`classification`/
`anonymization`/`extraction`.
"""
from __future__ import annotations

from report_builder.core.schemas import DocumentType, ValuationRecord

# Поля ValuationRecord, які порівнюються для точності витягування
# (усе, крім case_id, — це не поле об'єкта, а ідентифікатор справи).
_VALUATION_FIELD_NAMES = [
    "object_type",
    "address",
    "city",
    "district",
    "area_sqm",
    "floor",
    "condition",
    "year_built",
    "valuation_date",
    "purpose",
    "method",
    "value_amount",
    "price_per_sqm",
]


def classification_accuracy(
    predicted: dict[str, DocumentType], expected: dict[str, DocumentType]
) -> float:
    """Частка файлів, для яких передбачений тип збігається з очікуваним.

    Файли, відсутні в `expected`, не враховуються (значить, еталон для них
    не визначений). Порожній `expected` дає 0.0, а не ZeroDivisionError.
    """
    if not expected:
        return 0.0
    correct = sum(
        1 for file_name, expected_type in expected.items() if predicted.get(file_name) == expected_type
    )
    return correct / len(expected)


def field_extraction_accuracy(predicted: ValuationRecord, expected: ValuationRecord) -> float:
    """Частка полів об'єкта, значення яких збігається з очікуваним.

    Порівнюється лише `.value` кожного поля (не `source_document_id`/
    `source_page` — точність джерела рахується окремо, див.
    `field_source_accuracy`, якщо/коли з'явиться потреба).
    """
    correct = 0
    for field_name in _VALUATION_FIELD_NAMES:
        predicted_value = getattr(predicted, field_name).value
        expected_value = getattr(expected, field_name).value
        if predicted_value == expected_value:
            correct += 1
    return correct / len(_VALUATION_FIELD_NAMES)


def fabricated_field_count(predicted: ValuationRecord, expected: ValuationRecord) -> int:
    """Скільки полів модель "добудувала" (повернула значення там, де еталон
    каже, що поля в документі не було — `expected.value is None`).

    Правило 2 плану: порожнє поле краще за вигадане — ця метрика ловить
    саме порушення цього правила, а не просто неточність.
    """
    fabricated = 0
    for field_name in _VALUATION_FIELD_NAMES:
        expected_value = getattr(expected, field_name).value
        predicted_value = getattr(predicted, field_name).value
        if expected_value is None and predicted_value is not None:
            fabricated += 1
    return fabricated


def count_leaked_sensitive_values(anonymized_text: str, known_sensitive_values: list[str]) -> int:
    """Скільки відомих чутливих значень усе ще знаходяться (substring-пошук)
    у вже знеособленому тексті. 0 — знеособлення спрацювало повністю для
    цього набору значень.

    Простий substring-пошук навмисний: якщо значення (напр. ПІБ) лишилось у
    тексті буквально — це вже витік, незалежно від регістру/відмінка; складні
    випадки (відмінювання, скорочення) цей простий підхід пропустить — це
    відома межа методу, не баг.
    """
    return sum(1 for value in known_sensitive_values if value and value in anonymized_text)
