"""Групування файлів у справи за адресою або кадастровим номером.

Склеює файли в одну справу, навіть якщо вони завантажені врозкид (Етап 1).
"""
from __future__ import annotations

import re
import uuid

from report_builder.core.schemas import CaseGroup, GroupingKeyType, ParsedDocument

_CADASTRAL_NUMBER_RE = re.compile(r"\b\d{10}:\d{2}:\d{3}:\d{4}\b")


class CaseGrouper:
    """Визначає ключ групування (адреса/кадастровий номер) і формує CaseGroup-и.

    Приймає вже розпарсені документи (ParsedDocument) одного завантаження і
    повертає групи. Остаточне злиття з уже існуючими справами в Postgres —
    відповідальність виклику (через report_builder.storage.repository.CaseRepository),
    щоб grouper лишався чистою функцією без побічних ефектів.
    """

    def group(self, documents: list[ParsedDocument]) -> list[CaseGroup]:
        groups: dict[str, CaseGroup] = {}
        for document in documents:
            key_type, key_value = self._extract_key(document)
            if key_value is None:
                # Немає чіткого ключа -> окрема справа, групування вручну пізніше.
                key_type, key_value = GroupingKeyType.MANUAL, document.document_id

            existing = groups.get(key_value)
            if existing is None:
                groups[key_value] = CaseGroup(
                    case_id=str(uuid.uuid4()),
                    document_ids=[document.document_id],
                    grouping_key_type=key_type,
                    grouping_key_value=key_value,
                    confidence=1.0 if key_type != GroupingKeyType.MANUAL else 0.0,
                )
            else:
                existing.document_ids.append(document.document_id)

        return list(groups.values())

    def _extract_key(self, document: ParsedDocument) -> tuple[GroupingKeyType, str | None]:
        full_text = " ".join(block.text for block in document.blocks)

        cadastral_match = _CADASTRAL_NUMBER_RE.search(full_text)
        if cadastral_match:
            return GroupingKeyType.CADASTRAL_NUMBER, cadastral_match.group(0)

        address = self._extract_address(full_text)
        if address:
            return GroupingKeyType.ADDRESS, address

        return GroupingKeyType.MANUAL, None

    def _extract_address(self, text: str) -> str | None:
        """Нормалізує адресу з тексту документа.

        Точка розширення: повноцінний NER/regex для українських адрес.
        Поки заглушка — повертає None, щоб усі документи без кадастрового
        номера йшли на ручне групування, а не склеювались помилково.
        """
        return None
