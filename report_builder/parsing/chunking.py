"""Нарізка шматків для ембедінгів: за структурою, не за символами.

Замінює символьний chunk_text (1200/150) зі старого app.py. Шматок = абзац
або розділ, таблиця не ріжеться. Contextual retrieval: до кожного шматка
дописується назва файлу, розділ і короткий опис документа від LLM
(генерується один раз на файл, а не на шматок).
"""
from __future__ import annotations

from dataclasses import dataclass

from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import Document as LlamaDocument

from report_builder.core.schemas import BlockType, ParsedBlock, ParsedDocument


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    document_id: str
    page_number: int
    text: str
    block_type: BlockType
    context_prefix: str


class LlamaIndexParagraphSplitter:
    """Реальне використання LlamaIndex: розбиває занадто довгий абзац на
    менші шматки через `llama_index.core.node_parser.SentenceSplitter`.

    Це чиста операція над текстом (без мережі/моделей), тому працює без
    підключення до Ollama/хмари — відповідає плану, розділ "Нарізка за
    структурою": "HybridChunker з Docling або SentenceSplitter з LlamaIndex".
    Таблиці сюди ніколи не потрапляють — `StructuralChunker._table_to_chunk`
    цей шлях обходить.
    """

    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 100) -> None:
        self._splitter = SentenceSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    def split(self, text: str) -> list[str]:
        document = LlamaDocument(text=text)
        nodes = self._splitter.get_nodes_from_documents([document])
        return [node.get_content() for node in nodes]


class StructuralChunker:
    """Групує ParsedBlock-и в чанки за структурою документа.

    Шматок = абзац або таблиця (цілою, не розрізається). Занадто довгий
    абзац (довший за `paragraph_splitter`) розбивається далі через
    `LlamaIndexParagraphSplitter` — це і є "SentenceSplitter з LlamaIndex"
    із плану, застосований усередині вже структурно нарізаного абзацу, а не
    замість структурної нарізки.
    """

    def __init__(
        self,
        document_summary_provider: "DocumentSummaryProvider | None" = None,
        paragraph_splitter: LlamaIndexParagraphSplitter | None = None,
        max_paragraph_chars: int = 1500,
    ) -> None:
        self._document_summary_provider = document_summary_provider
        self._paragraph_splitter = paragraph_splitter or LlamaIndexParagraphSplitter()
        self._max_paragraph_chars = max_paragraph_chars

    def chunk(self, parsed: ParsedDocument, file_name: str) -> list[Chunk]:
        context_prefix = self._build_context_prefix(parsed, file_name)
        chunks: list[Chunk] = []
        for block in parsed.blocks:
            if block.block_type == BlockType.TABLE:
                chunks.append(self._table_to_chunk(block, context_prefix))
            elif block.block_type == BlockType.PARAGRAPH:
                chunks.extend(self._paragraph_to_chunks(block, context_prefix))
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

    def _paragraph_to_chunks(self, block: ParsedBlock, context_prefix: str) -> list[Chunk]:
        if len(block.text) <= self._max_paragraph_chars:
            return [
                Chunk(
                    chunk_id=block.block_id,
                    document_id=block.document_id,
                    page_number=block.page_number,
                    text=block.text,
                    block_type=BlockType.PARAGRAPH,
                    context_prefix=context_prefix,
                )
            ]

        pieces = self._paragraph_splitter.split(block.text)
        return [
            Chunk(
                chunk_id=f"{block.block_id}:{index}",
                document_id=block.document_id,
                page_number=block.page_number,
                text=piece,
                block_type=BlockType.PARAGRAPH,
                context_prefix=context_prefix,
            )
            for index, piece in enumerate(pieces)
        ]


class DocumentSummaryProvider:
    """Генерує короткий опис документа один раз на файл (contextual retrieval).

    Точка розширення: реальний виклик малої локальної моделі через Ollama.
    """

    def summarize(self, parsed: ParsedDocument) -> str:
        raise NotImplementedError(
            "Генерація опису документа через Ollama ще не реалізована."
        )
