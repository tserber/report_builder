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


# ---------------------------------------------------------------------------
# Архів старих звітів (план, розділ "Роль архіву старих звітів").
# Старі звіти НЕ є джерелом аналогів — ці таблиці лише для шаблонів розділів,
# прикладів стилю й бази справ для повторних об'єктів. Повної міграції старих
# форматів немає: з архіву беруться тільки звіти, з яких роблять шаблони й
# розділи; решта отримує лише запис у ArchivedCaseRecord.
# ---------------------------------------------------------------------------


class TypicalSectionRecord(Base):
    """Бібліотека типових розділів зі старих звітів: опис району, методологія,
    юридичні розділи, припущення й обмеження."""

    __tablename__ = "typical_sections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    section_type: Mapped[str] = mapped_column(String(64), index=True)
    object_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_report_reference: Mapped[str] = mapped_column(String(512))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class StyleExampleRecord(Base):
    """Кілька найкращих звітів як приклади структури й мови компанії."""

    __tablename__ = "style_examples"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source_report_reference: Mapped[str] = mapped_column(String(512))
    text: Mapped[str] = mapped_column(Text)
    rating_note: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ArchivedCaseRecord(Base):
    """База справ зі старого архіву: структурований запис для повторних
    об'єктів (коли клієнт приходить з тим самим майном). НЕ джерело
    аналогів — лише довідка про минулу роботу з цим об'єктом."""

    __tablename__ = "archived_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    object_description: Mapped[str] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(String(512), nullable=True, index=True)
    object_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    valuation_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    value_amount: Mapped[str | None] = mapped_column(String(64), nullable=True)
    document_references: Mapped[dict] = mapped_column(JSON, default=dict)
    source_report_reference: Mapped[str] = mapped_column(String(512))
