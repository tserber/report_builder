"""Нарізка шматків для ембедінгів: за структурою, не за символами.

Замінює символьний chunk_text (1200/150) зі старого app.py. Шматок = абзац
або розділ, таблиця не ріжеться. Contextual retrieval: до кожного шматка
дописується назва файлу, розділ і короткий опис документа від LLM
(генерується один раз на файл, а не на шматок).
"""
from __future__ import annotations

from dataclasses import dataclass

from report_builder.core.schemas import BlockType, ParsedBlock, ParsedDocument


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    document_id: str
    page_number: int
    text: str
    block_type: BlockType
    context_prefix: str


class StructuralChunker:
    """Групує ParsedBlock-и в чанки за структурою документа.

    Використовує HybridChunker з Docling або SentenceSplitter з LlamaIndex
    як бекенд (обирається на етапі підключення залежностей) — тут лише
    контракт виходу (`Chunk`) і правило "таблиця = окремий, нерозрізаний чанк".
    """

    def __init__(self, document_summary_provider: "DocumentSummaryProvider | None" = None) -> None:
        self._document_summary_provider = document_summary_provider

    def chunk(self, parsed: ParsedDocument, file_name: str) -> list[Chunk]:
        context_prefix = self._build_context_prefix(parsed, file_name)
        chunks: list[Chunk] = []
        for block in parsed.blocks:
            if block.block_type == BlockType.TABLE:
                chunks.append(self._table_to_chunk(block, context_prefix))
            elif block.block_type == BlockType.PARAGRAPH:
                chunks.append(self._paragraph_to_chunk(block, context_prefix))
            # HEADING і PAGE_IMAGE самі по собі в окремі чанки не йдуть —
            # HEADING приєднується до наступного параграфа (TODO: реалізувати
            # групування заголовок+параграф, зараз заголовки відкидаються).
        return chunks

    def _build_context_prefix(self, parsed: ParsedDocument, file_name: str) -> str:
        summary = ""
        if self._document_summary_provider is not None:
            summary = self._document_summary_provider.summarize(parsed)
        return f"[Файл: {file_name}] {summary}".strip()

    def _table_to_chunk(self, block: ParsedBlock, context_prefix: str) -> Chunk:
        return Chunk(
            chunk_id=block.block_id,
            document_id=block.document_id,
            page_number=block.page_number,
            text=block.text,
            block_type=BlockType.TABLE,
            context_prefix=context_prefix,
        )

    def _paragraph_to_chunk(self, block: ParsedBlock, context_prefix: str) -> Chunk:
        return Chunk(
            chunk_id=block.block_id,
            document_id=block.document_id,
            page_number=block.page_number,
            text=block.text,
            block_type=BlockType.PARAGRAPH,
            context_prefix=context_prefix,
        )


class DocumentSummaryProvider:
    """Генерує короткий опис документа один раз на файл (contextual retrieval).

    Точка розширення: реальний виклик малої локальної моделі через Ollama.
    """

    def summarize(self, parsed: ParsedDocument) -> str:
        raise NotImplementedError(
            "Генерація опису документа через Ollama ще не реалізована."
        )
