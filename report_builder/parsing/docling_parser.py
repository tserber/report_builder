"""Парсинг через Docling: структура, таблиці, OCR для сканів.

Замінює `extract_text` зі старого app.py (pypdf/docx2txt). Таблиця ніколи не
розрізається текстовим чанкером — тут вона виходить окремим ParsedBlock.
"""
from __future__ import annotations

from pathlib import Path

from report_builder.core.exceptions import ParsingError
from report_builder.core.schemas import BlockType, ParsedBlock, ParsedDocument


class DoclingParser:
    """Тонка обгортка над `docling.document_converter.DocumentConverter`.

    Сам `DocumentConverter` важкий (тягне OCR-моделі), тому створюється лінькo
    і єдиний раз на процес — див. `_get_converter`.
    """

    def __init__(self) -> None:
        self._converter = None

    def _get_converter(self):
        if self._converter is None:
            from docling.document_converter import DocumentConverter

            self._converter = DocumentConverter()
        return self._converter

    def parse(self, document_id: str, file_path: Path) -> ParsedDocument:
        converter = self._get_converter()
        try:
            result = converter.convert(str(file_path))
        except Exception as exc:  # noqa: BLE001 - перетворюємо в доменний виняток
            raise ParsingError(f"Docling не зміг розібрати {file_path}: {exc}") from exc

        blocks = list(self._to_blocks(document_id, result))
        ocr_used = getattr(result, "ocr_used", False)
        page_count = getattr(result.document, "num_pages", lambda: 0)()

        return ParsedDocument(
            document_id=document_id,
            blocks=blocks,
            page_count=page_count,
            ocr_used=ocr_used,
        )

    def _to_blocks(self, document_id: str, result) -> list[ParsedBlock]:  # noqa: ANN001
        """Мапить Docling-документ у ParsedBlock-и.

        Точка розширення: реальна структура об'єкта `result.document` залежить
        від версії docling (DoclingDocument API). Тут лише контракт виходу —
        деталі ітерації по `result.document.iterate_items()` чи подібному
        методу дописуються разом із закріпленням версії пакета в
        requirements.txt.
        """
        raise NotImplementedError(
            "Мапінг DoclingDocument -> ParsedBlock ще не реалізований. "
            "Зафіксувати версію docling і написати конвертацію заголовків/"
            "абзаців/таблиць/сторінок-зображень у ParsedBlock."
        )


def classify_block_type(raw_label: str) -> BlockType:
    """Допоміжна функція мапінгу міток Docling у наш enum BlockType."""
    mapping = {
        "title": BlockType.HEADING,
        "section_header": BlockType.HEADING,
        "text": BlockType.PARAGRAPH,
        "paragraph": BlockType.PARAGRAPH,
        "table": BlockType.TABLE,
        "picture": BlockType.PAGE_IMAGE,
    }
    return mapping.get(raw_label, BlockType.PARAGRAPH)
