"""Міжмодульні контракти (Pydantic-моделі).

Жоден модуль не імпортує внутрішні типи іншого модуля — тільки типи звідси.
Див. docs/ARCHITECTURE.md, розділ 3.
"""
from __future__ import annotations

import enum
from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# 3.1 ingestion -> parsing
# ---------------------------------------------------------------------------

class IngestionStatus(str, enum.Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"
    DUPLICATE = "duplicate"


class IngestedDocument(BaseModel):
    document_id: str
    original_filename: str
    storage_path: str
    sha256: str
    mime_type: str
    status: IngestionStatus = IngestionStatus.QUEUED
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)


# ---------------------------------------------------------------------------
# 3.2 parsing -> classification, grouping, anonymization
# ---------------------------------------------------------------------------

class BlockType(str, enum.Enum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    TABLE = "table"
    PAGE_IMAGE = "page_image"


class ParsedBlock(BaseModel):
    block_id: str
    document_id: str
    page_number: int
    block_type: BlockType
    text: str
    # Для TABLE — рядки/колонки у вигляді списку списків рядків, інакше None.
    table_data: Optional[list[list[str]]] = None


class ParsedDocument(BaseModel):
    document_id: str
    blocks: list[ParsedBlock]
    page_count: int
    ocr_used: bool = False


# ---------------------------------------------------------------------------
# 3.3 classification -> grouping, ingestion
# ---------------------------------------------------------------------------

class DocumentType(str, enum.Enum):
    VALUATION_REPORT = "valuation_report"
    TECH_PASSPORT = "tech_passport"
    REGISTRY_EXTRACT = "registry_extract"
    CONTRACT = "contract"
    INVOICE = "invoice"
    PHOTO = "photo"
    OTHER = "other"


class DocumentClassification(BaseModel):
    document_id: str
    document_type: DocumentType
    confidence: float = Field(ge=0.0, le=1.0)
    needs_manual_review: bool = False
    # Провенанс (core.versioning): яка модель/промпт/версія таксономії дали
    # цей результат. None, якщо класифікація зроблена не через стандартний
    # DocumentClassifier (напр. вручну людиною).
    model_name: Optional[str] = None
    prompt_version: Optional[str] = None
    taxonomy_version: Optional[str] = None


# ---------------------------------------------------------------------------
# 3.4 grouping -> storage
# ---------------------------------------------------------------------------

class GroupingKeyType(str, enum.Enum):
    ADDRESS = "address"
    CADASTRAL_NUMBER = "cadastral_number"
    MANUAL = "manual"


class CaseGroup(BaseModel):
    case_id: str
    document_ids: list[str]
    grouping_key_type: GroupingKeyType
    grouping_key_value: str
    confidence: float = Field(ge=0.0, le=1.0)


# ---------------------------------------------------------------------------
# 3.5 / 3.6 anonymization <-> extraction
# ---------------------------------------------------------------------------

class AnonymizationRequest(BaseModel):
    case_id: str
    document_id: str
    blocks: list[ParsedBlock]


class PlaceholderEntry(BaseModel):
    placeholder: str  # напр. "ОСОБА_1"
    original_value: str
    entity_type: str  # PERSON, ADDRESS, EDRPOU, IPN, PHONE, DOCUMENT_NUMBER...


class PlaceholderMap(BaseModel):
    """НІКОЛИ не покидає локальний контур (storage). У хмару не передається."""

    case_id: str
    entries: list[PlaceholderEntry]


class AnonymizedText(BaseModel):
    case_id: str
    document_id: str
    text_with_placeholders: str
    residual_risk_flagged: bool = False
    # Провенанс (core.versioning): яка версія набору правил знеособлення
    # (regex + Presidio/NER + Qwen-контролер) застосовувалась. Критично для
    # аудиту NDA-інцидентів — "яким саме правилом це мало бути очищено".
    ruleset_version: Optional[str] = None


class ValuationField(BaseModel):
    """Одне поле об'єкта оцінки. value=None краще за вигадане значення."""

    value: Optional[Any] = None
    source_document_id: Optional[str] = None
    source_page: Optional[int] = None


class ValuationRecord(BaseModel):
    case_id: str
    object_type: ValuationField = Field(default_factory=ValuationField)
    address: ValuationField = Field(default_factory=ValuationField)
    city: ValuationField = Field(default_factory=ValuationField)
    district: ValuationField = Field(default_factory=ValuationField)
    area_sqm: ValuationField = Field(default_factory=ValuationField)
    floor: ValuationField = Field(default_factory=ValuationField)
    condition: ValuationField = Field(default_factory=ValuationField)
    year_built: ValuationField = Field(default_factory=ValuationField)
    valuation_date: ValuationField = Field(default_factory=ValuationField)
    purpose: ValuationField = Field(default_factory=ValuationField)
    method: ValuationField = Field(default_factory=ValuationField)
    value_amount: ValuationField = Field(default_factory=ValuationField)
    price_per_sqm: ValuationField = Field(default_factory=ValuationField)
    # Провенанс (core.versioning): яка хмарна модель і версія промпту
    # витягли ці поля. None для записів, що не прийшли з CloudFieldExtractor
    # (напр. ручне введення оцінювачем, нормалізовані ринкові оголошення).
    extraction_model_name: Optional[str] = None
    extraction_prompt_version: Optional[str] = None


# Єдине джерело правди для переліку полів-об'єктів ValuationRecord (без
# case_id і без двох полів провенансу вище) — щоб ніхто не ітерував
# `model_dump()` наосліп і не плутав метадані з полями об'єкта
# (storage.repository.CaseRepository.save_fields, eval.metrics).
VALUATION_RECORD_FIELD_NAMES: tuple[str, ...] = (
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
)


# ---------------------------------------------------------------------------
# 3.7 / 3.8 storage <-> search <-> agent
# ---------------------------------------------------------------------------

class FieldFilter(BaseModel):
    field_name: str
    value: Any
    operator: str = "eq"  # eq, gte, lte, range


class AnalogSearchQuery(BaseModel):
    case_id: str
    filters: list[FieldFilter] = Field(default_factory=list)
    free_text: str = ""
    limit: int = 20
    as_of_date: Optional[date] = None


class AnalogSource(str, enum.Enum):
    MARKET_LISTING = "market_listing"
    ARCHIVE_REPORT_STYLE_ONLY = "archive_report_style_only"


class AnalogSearchResult(BaseModel):
    analog_id: str
    score: float
    source: AnalogSource
    payload: ValuationRecord


# ---------------------------------------------------------------------------
# 3.9 agent -> calculation
# ---------------------------------------------------------------------------

class CalculationRequest(BaseModel):
    case_id: str
    template_id: str
    record: ValuationRecord
    confirmed_analogs: list[AnalogSearchResult]


class CalculationResult(BaseModel):
    case_id: str
    filled_workbook_path: str
    final_value: Optional[float] = None
    currency: str = "UAH"
    # Провенанс (core.versioning.excel_template_registry): яка саме версія
    # Excel-шаблону рахувала. План, Ризики: "Excel-шаблони змінюються" —
    # без цього поля неможливо відтворити старий розрахунок після правки
    # шаблону. None, доки calculation.excel_writer не підключений до реєстру.
    template_version: Optional[str] = None


# ---------------------------------------------------------------------------
# 3.10 agent -> reporting
# ---------------------------------------------------------------------------

class ReportRequest(BaseModel):
    case_id: str
    calculation: CalculationResult
    record: ValuationRecord
    confirmed_analogs: list[AnalogSearchResult]
    placeholder_map: PlaceholderMap


class ReportResult(BaseModel):
    case_id: str
    docx_path: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    # Провенанс (core.versioning): яка хмарна модель/промпт писали текст
    # розділів і яка версія Word-шаблону (word_template_registry) збирала
    # .docx. None, доки reporting.word_builder не підключений до реєстрів.
    report_model_name: Optional[str] = None
    report_prompt_version: Optional[str] = None
    word_template_version: Optional[str] = None


# ---------------------------------------------------------------------------
# 3.13 scraping -> search/storage (Етап 4, "Ринкові оголошення зі скрапінгу")
# ---------------------------------------------------------------------------

class RawListing(BaseModel):
    """Сире оголошення одразу зі скрапера, до нормалізації в ValuationRecord.

    Поля навмисно вільні (`raw_fields: dict`), бо кожен сайт має свою
    розмітку — нормалізація (site-specific parsing) відповідальність
    `scraping.normalizer`, не контракту.
    """

    source_site: str
    url: str
    scraped_at: datetime = Field(default_factory=datetime.utcnow)
    listing_date: Optional[date] = None
    raw_fields: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Еталони / метрики (Етап 0)
# ---------------------------------------------------------------------------

class EvalCase(BaseModel):
    case_id: str
    source_files: list[str]
    expected_document_types: dict[str, DocumentType]
    expected_fields: ValuationRecord
    expected_sensitive_spans_cleared: bool = True
    # Відомі чутливі значення із сирих файлів (ПІБ, адреса, ЄДРПОУ/ІПН тощо),
    # яких НЕ повинно лишитись у знеособленому тексті. Використовується
    # eval.metrics.count_leaked_sensitive_values для перевірки знеособлення.
    known_sensitive_values: list[str] = Field(default_factory=list)


class EvalMetrics(BaseModel):
    classification_accuracy: float
    field_extraction_accuracy: float
    anonymization_leak_count: int
    analog_recall_at_5: Optional[float] = None
