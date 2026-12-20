# report_builder/parsing — контекст для агента

Частина шару 2 "Обробка". Відповідає за перетворення сирого файлу (PDF/DOCX/
скан) у структурований `ParsedDocument` (report_builder.core.schemas) і далі в
чанки для ембедінгів.

- `docling_parser.py` — `DoclingParser.parse(document_id, file_path) ->
  ParsedDocument`. Обгортка над `docling.DocumentConverter`. Метод `_to_blocks`
  навмисно `NotImplementedError` — мапінг `DoclingDocument -> ParsedBlock`
  залежить від конкретної версії пакета docling і ще не зафіксований.
- `chunking.py` — `StructuralChunker.chunk(parsed, file_name) -> list[Chunk]`.
  Шматок = абзац або таблиця (цілою, не розрізається). Занадто довгий абзац
  (> `max_paragraph_chars`, за замовчуванням 1500) далі розбивається через
  `LlamaIndexParagraphSplitter` (**реальне використання LlamaIndex**:
  `llama_index.core.node_parser.SentenceSplitter` — чиста операція над
  текстом, без мережі/моделей). `DocumentSummaryProvider` — опис файлу для
  contextual retrieval, один раз на файл; поки заглушка.

## Залежності
Залежить тільки від `core`. Використовується `classification`, `grouping`,
`anonymization` (через `ParsedDocument`/`ParsedBlock`) і майбутнім
`extraction`/`search` (через `Chunk`).

## Нереалізовано / TODO
- `DoclingParser._to_blocks` — реальний мапінг (найкритичніший TODO шару,
  усе інше в проєкті залежить від структурованого виходу парсингу).
- `StructuralChunker` відкидає HEADING-блоки замість приєднання до наступного
  параграфа — додати групування.
- `DocumentSummaryProvider.summarize` — виклик малої моделі через Ollama.
- Немає обробки .docx (лишається точкою розширення поруч із PDF/OCR).

**Увага:** при зміні мапінгу Docling або формату `Chunk` онови цей
CONTEXT.md у тому ж коміті.
