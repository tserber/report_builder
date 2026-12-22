"""Класифікація типу документа малою локальною моделлю (Ollama) через Pydantic.

Відповідь завжди відповідає фіксованому enum DocumentType — модель не може
"вигадати" новий тип, бо структурований вивід валідується Pydantic-схемою.
Невпевнені файли (confidence < threshold) позначаються needs_manual_review.
"""
from __future__ import annotations

from report_builder.core.config import get_settings
from report_builder.core.schemas import DocumentClassification, DocumentType, ParsedDocument
from report_builder.core.versioning import (
    ClassificationTaxonomyVersion,
    PromptVersion,
    classification_taxonomy_registry,
    prompt_registry,
)

_PROMPT_NAME = "classification.document_type"
_TAXONOMY_NAME = "classification.document_type"

# Версія v1: інструкція моделі + перелік типів із enum DocumentType. Якщо
# енум типів зміниться — зареєструвати нову версію (v2) тут І в
# classification_taxonomy_registister нижче, не редагувати v1 на місці
# (історія версій має лишатись правдивою).
prompt_registry.register(
    PromptVersion(
        name=_PROMPT_NAME,
        version="v1",
        template=(
            "Визнач тип документа оцінювача нерухомості за назвою файлу й "
            "текстом перших сторінок. Обери РІВНО ОДИН тип зі списку: "
            f"{', '.join(t.value for t in DocumentType)}. "
            "Якщо не впевнений — усе одно обери найближчий тип і вкажи низьку "
            "впевненість (confidence), не вигадуй нового типу поза списком."
        ),
        notes="Початкова версія промпту з плану (Етап 1), ще не звірена на "
        "реальних файлах.",
    )
)
classification_taxonomy_registry.register(
    ClassificationTaxonomyVersion(
        name=_TAXONOMY_NAME,
        version="v1",
        document_types=tuple(t.value for t in DocumentType),
        notes="Список типів з плану 'з голови' — має бути переглянутий після "
        "прогону сотні реальних файлів (Етап 1, план).",
    )
)


class _ClassifierOutput:
    """Проміжна схема структурованого виводу моделі (до перетворення в контракт)."""

    document_type: DocumentType
    confidence: float


class DocumentClassifier:
    """Обгортка над локальною моделлю Ollama для класифікації типу документа."""

    def __init__(
        self,
        model_name: str | None = None,
        prompt_version: str | None = None,
        taxonomy_version: str | None = None,
    ) -> None:
        settings = get_settings()
        self._model_name = model_name or settings.classification_model
        self._confidence_threshold = settings.classification_confidence_threshold
        # None (за замовчуванням) означає "взяти latest" на момент виклику
        # classify() — кожен прогін на еталоні (report_builder.eval) тоді сам
        # фіксує, яка версія фактично використалась, через поле результату.
        self._prompt_version = prompt_version
        self._taxonomy_version = taxonomy_version

    def classify(self, parsed: ParsedDocument, original_filename: str) -> DocumentClassification:
        prompt = prompt_registry.get(_PROMPT_NAME, self._prompt_version)
        taxonomy = classification_taxonomy_registry.get(_TAXONOMY_NAME, self._taxonomy_version)
        prompt_context = self._build_prompt_context(parsed, original_filename, prompt.template)
        raw_output = self._call_model(prompt_context)
        needs_review = raw_output.confidence < self._confidence_threshold
        return DocumentClassification(
            document_id=parsed.document_id,
            document_type=raw_output.document_type,
            confidence=raw_output.confidence,
            needs_manual_review=needs_review,
            model_name=self._model_name,
            prompt_version=prompt.version,
            taxonomy_version=taxonomy.version,
        )

    def _build_prompt_context(
        self, parsed: ParsedDocument, original_filename: str, prompt_template: str
    ) -> str:
        """Бере назву файлу й перші сторінки (не весь документ) для класифікації."""
        first_pages_text = " ".join(
            block.text for block in parsed.blocks if block.page_number <= 2
        )
        return (
            f"{prompt_template}\n\n"
            f"Назва файлу: {original_filename}\nПерші сторінки:\n{first_pages_text}"
        )

    def _call_model(self, prompt_context: str) -> _ClassifierOutput:
        """Викликає Ollama зі структурованим виводом (Pydantic schema -> JSON mode).

        Точка розширення: реальний HTTP-виклик до self._model_name через
        ollama-python або httpx, з форматом response_format=DocumentType-enum.
        """
        raise NotImplementedError(
            f"Виклик локальної моделі {self._model_name} через Ollama ще не реалізований."
        )
