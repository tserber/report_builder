"""Приймання файлів: хеш проти дублікатів, запис у реєстр, постановка в чергу.

Відповідає розділу "1. Приймання" та Етапу 1 ("Реєстр документів у Postgres").
"""
from __future__ import annotations

import hashlib
import mimetypes
import shutil
from pathlib import Path

from report_builder.core.config import get_settings
from report_builder.core.exceptions import DuplicateDocumentError
from report_builder.core.schemas import IngestedDocument, IngestionStatus
from report_builder.storage.repository import DocumentRepository


def _sha256_of_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class IngestionService:
    """Точка входу для "Справа (оцінювач)": перетягує файли -> тут вони реєструються."""

    def __init__(self, repository: DocumentRepository | None = None) -> None:
        self._repository = repository or DocumentRepository()
        self._settings = get_settings()

    def ingest_file(self, source_path: Path, case_label: str | None = None) -> IngestedDocument:
        """Копіює файл у сховище, реєструє його і повертає IngestedDocument.

        Дублікат (той самий sha256) не копіюється повторно — кидає
        DuplicateDocumentError, щоб виклик (API/бот) міг показати це оцінювачу.
        """
        sha256 = _sha256_of_file(source_path)

        existing = self._repository.find_by_sha256(sha256)
        if existing is not None:
            raise DuplicateDocumentError(
                f"document with sha256={sha256} already registered as {existing.document_id}"
            )

        destination_dir = self._settings.storage_root / (case_label or "unsorted")
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination_path = destination_dir / source_path.name
        shutil.copy2(source_path, destination_path)

        mime_type, _ = mimetypes.guess_type(source_path.name)
        document = IngestedDocument(
            document_id=_generate_document_id(sha256),
            original_filename=source_path.name,
            storage_path=str(destination_path),
            sha256=sha256,
            mime_type=mime_type or "application/octet-stream",
            status=IngestionStatus.QUEUED,
        )
        self._repository.save(document)
        self._enqueue_processing(document)
        return document

    def _enqueue_processing(self, document: IngestedDocument) -> None:
        """Ставить завдання обробки в чергу (Celery/RabbitMQ).

        `process_document_task` сама ще не реалізована (NotImplementedError
        всередині) — виклик `.delay(...)` тут навмисно не додається, доки
        таска не готова виконувати реальну роботу.
        """
        raise NotImplementedError(
            "Виклик report_builder.ingestion.tasks.process_document_task.delay(...) "
            f"для document_id={document.document_id} ще не підключений: сама "
            "таска поки теж NotImplementedError."
        )


def _generate_document_id(sha256: str) -> str:
    return sha256[:32]
