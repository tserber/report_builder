"""Єдина точка доступу до Postgres для решти модулів.

Правило: інші модулі ніколи не імпортують `report_builder.storage.models`
(SQLAlchemy) напряму і не пишуть SQL. Вони викликають функції тут і
обмінюються об'єктами з `report_builder.core.schemas`.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from report_builder.core.config import get_settings
from report_builder.core.schemas import (
    VALUATION_RECORD_FIELD_NAMES,
    CaseGroup,
    DocumentClassification,
    IngestedDocument,
    PlaceholderMap,
    ValuationRecord,
)
from report_builder.storage import models

_engine = None
_SessionLocal: sessionmaker | None = None


def _get_session_factory() -> sessionmaker:
    global _engine, _SessionLocal
    if _SessionLocal is None:
        settings = get_settings()
        _engine = create_engine(settings.postgres_dsn, future=True)
        _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    return _SessionLocal


@contextmanager
def session_scope() -> Iterator[Session]:
    session = _get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def create_schema() -> None:
    """Створює таблиці, якщо їх немає. Для продакшена — Alembic-міграції (TODO)."""
    settings = get_settings()
    engine = create_engine(settings.postgres_dsn, future=True)
    models.Base.metadata.create_all(engine)


class DocumentRepository:
    """CRUD над реєстром документів (Етап 1)."""

    def find_by_sha256(self, sha256: str) -> IngestedDocument | None:
        with session_scope() as session:
            row = (
                session.query(models.DocumentRecord)
                .filter(models.DocumentRecord.sha256 == sha256)
                .one_or_none()
            )
            return _to_ingested_document(row) if row else None

    def save(self, document: IngestedDocument) -> None:
        with session_scope() as session:
            row = models.DocumentRecord(
                document_id=document.document_id,
                original_filename=document.original_filename,
                storage_path=document.storage_path,
                sha256=document.sha256,
                mime_type=document.mime_type,
                status=document.status.value,
                uploaded_at=document.uploaded_at,
            )
            session.merge(row)

    def apply_classification(self, classification: DocumentClassification) -> None:
        with session_scope() as session:
            row = session.get(models.DocumentRecord, classification.document_id)
            if row is None:
                raise ValueError(f"unknown document_id={classification.document_id}")
            row.document_type = classification.document_type.value
            row.classification_confidence = classification.confidence
            row.needs_manual_review = classification.needs_manual_review

    def assign_case(self, document_id: str, case_id: str) -> None:
        with session_scope() as session:
            row = session.get(models.DocumentRecord, document_id)
            if row is None:
                raise ValueError(f"unknown document_id={document_id}")
            row.case_id = case_id


class CaseRepository:
    """CRUD над справами (Етап 1) та полями об'єкта (Етап 3)."""

    def save_group(self, group: CaseGroup) -> None:
        with session_scope() as session:
            case = models.CaseRecord(
                case_id=group.case_id,
                grouping_key_type=group.grouping_key_type.value,
                grouping_key_value=group.grouping_key_value,
            )
            session.merge(case)

    def save_fields(self, record: ValuationRecord) -> None:
        """Пише лише фактичні поля об'єкта (`VALUATION_RECORD_FIELD_NAMES`),
        НЕ весь `model_dump()` запису — бо `ValuationRecord` з версії з
        провенансом (`extraction_model_name`/`extraction_prompt_version`,
        core/versioning.py) має й нефальовані (плоскі) поля верхнього рівня,
        які зламали б розбір `field["value"]` нижче, якби ми ітерували все.

        TODO: самі `extraction_model_name`/`extraction_prompt_version` поки
        що ніде не персистуються (немає для них колонки/таблиці) — див.
        report_builder/storage/CONTEXT.md.
        """
        with session_scope() as session:
            for field_name in VALUATION_RECORD_FIELD_NAMES:
                field = getattr(record, field_name)
                row = models.ValuationFieldRecord(
                    case_id=record.case_id,
                    field_name=field_name,
                    value=None if field.value is None else str(field.value),
                    source_document_id=field.source_document_id,
                    source_page=field.source_page,
                )
                session.add(row)


class PlaceholderRepository:
    """Таблиця плейсхолдерів — ніколи не читається кодом, що ходить у хмару."""

    def save_map(self, placeholder_map: PlaceholderMap) -> None:
        with session_scope() as session:
            for entry in placeholder_map.entries:
                row = models.PlaceholderRecord(
                    case_id=placeholder_map.case_id,
                    placeholder=entry.placeholder,
                    original_value=entry.original_value,
                    entity_type=entry.entity_type,
                )
                session.add(row)

    def load_map(self, case_id: str) -> PlaceholderMap:
        from report_builder.core.schemas import PlaceholderEntry

        with session_scope() as session:
            rows = (
                session.query(models.PlaceholderRecord)
                .filter(models.PlaceholderRecord.case_id == case_id)
                .all()
            )
            return PlaceholderMap(
                case_id=case_id,
                entries=[
                    PlaceholderEntry(
                        placeholder=r.placeholder,
                        original_value=r.original_value,
                        entity_type=r.entity_type,
                    )
                    for r in rows
                ],
            )


class ArchiveRepository:
    """CRUD над бібліотекою типових розділів, прикладами стилю і базою справ
    старого архіву (план, розділ "Роль архіву старих звітів"). Використовується
    модулем `report_builder.archive`, не `report_builder.search` — векторний
    пошук по архіву "лише зверху" (знайти схожий опис/розділ), не повний RAG.
    """

    def save_typical_section(
        self, section_type: str, text: str, source_report_reference: str, object_type: str | None = None
    ) -> None:
        with session_scope() as session:
            session.add(
                models.TypicalSectionRecord(
                    section_type=section_type,
                    object_type=object_type,
                    source_report_reference=source_report_reference,
                    text=text,
                )
            )

    def list_typical_sections(self, section_type: str) -> list[str]:
        with session_scope() as session:
            rows = (
                session.query(models.TypicalSectionRecord)
                .filter(models.TypicalSectionRecord.section_type == section_type)
                .all()
            )
            return [row.text for row in rows]

    def save_style_example(self, text: str, source_report_reference: str, rating_note: str | None = None) -> None:
        with session_scope() as session:
            session.add(
                models.StyleExampleRecord(
                    text=text,
                    source_report_reference=source_report_reference,
                    rating_note=rating_note,
                )
            )

    def list_style_examples(self, limit: int = 5) -> list[str]:
        with session_scope() as session:
            rows = session.query(models.StyleExampleRecord).limit(limit).all()
            return [row.text for row in rows]

    def save_archived_case(
        self,
        object_description: str,
        source_report_reference: str,
        address: str | None = None,
        object_type: str | None = None,
    ) -> None:
        with session_scope() as session:
            session.add(
                models.ArchivedCaseRecord(
                    object_description=object_description,
                    address=address,
                    object_type=object_type,
                    source_report_reference=source_report_reference,
                )
            )

    def find_archived_cases_by_address(self, address: str) -> list[str]:
        """Пошук повторних об'єктів за точним збігом адреси (найпростіший
        варіант). Векторний пошук по описах — TODO, точка розширення поруч із
        `search.hybrid_search`."""
        with session_scope() as session:
            rows = (
                session.query(models.ArchivedCaseRecord)
                .filter(models.ArchivedCaseRecord.address == address)
                .all()
            )
            return [row.object_description for row in rows]


def _to_ingested_document(row: models.DocumentRecord) -> IngestedDocument:
    from report_builder.core.schemas import IngestionStatus

    return IngestedDocument(
        document_id=row.document_id,
        original_filename=row.original_filename,
        storage_path=row.storage_path,
        sha256=row.sha256,
        mime_type=row.mime_type,
        status=IngestionStatus(row.status),
        uploaded_at=row.uploaded_at,
    )
