"""ORM-моделі Postgres — джерело правди (3. Сховище).

Таблиці відповідають контрактам у report_builder.core.schemas, але це окремий шар:
schemas.py — це контракти між модулями в пам'яті, models.py — це персистентність.
Конвертація робиться явно в storage.repository, щоб інші модулі ніколи не
імпортували SQLAlchemy-класи напряму.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _uuid() -> str:
    return str(uuid.uuid4())


class DocumentRecord(Base):
    """Реєстр документів (Етап 1, "Реєстр документів у Postgres")."""

    __tablename__ = "documents"

    document_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    original_filename: Mapped[str] = mapped_column(String(512))
    storage_path: Mapped[str] = mapped_column(String(1024))
    sha256: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    mime_type: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="queued")
    schema_version: Mapped[int] = mapped_column(Integer, default=1)
    document_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    classification_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    needs_manual_review: Mapped[bool] = mapped_column(Boolean, default=False)
    case_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("cases.case_id"), nullable=True, index=True
    )
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    case: Mapped["CaseRecord | None"] = relationship(back_populates="documents")


class CaseRecord(Base):
    """Справа — об'єднання документів за адресою/кадастровим номером."""

    __tablename__ = "cases"

    case_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    grouping_key_type: Mapped[str] = mapped_column(String(32))
    grouping_key_value: Mapped[str] = mapped_column(String(512), index=True)
    owner_label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    documents: Mapped[list[DocumentRecord]] = relationship(back_populates="case")


class PlaceholderRecord(Base):
    """Таблиця відповідностей плейсхолдер -> реальне значення.

    Критичний контроль доступу: ніколи не читається з коду, який ходить у
    хмару. Окрема таблиця, окрема на кожну справу логічно (фільтр по case_id).
    """

    __tablename__ = "placeholders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.case_id"), index=True)
    placeholder: Mapped[str] = mapped_column(String(64))
    original_value: Mapped[str] = mapped_column(Text)
    entity_type: Mapped[str] = mapped_column(String(64))


class ValuationFieldRecord(Base):
    """Витягнуті поля об'єкта, по одному рядку на поле (джерело: файл+сторінка)."""

    __tablename__ = "valuation_fields"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.case_id"), index=True)
    field_name: Mapped[str] = mapped_column(String(64))
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_document_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    source_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    edited_by_human: Mapped[bool] = mapped_column(Boolean, default=False)


class AuditLogRecord(Base):
    """Журнал змін розрахунку: хто, коли, що (аналог/коригування/шаблон)."""

    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.case_id"), index=True)
    actor: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(64))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
