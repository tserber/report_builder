"""Еталонний набір і метрики (Етап 0 — "обов'язковий", без нього не видно,
чи стало краще, план, Правило 6: "Кожна зміна заміряється до і після").

Запускається окремим скриптом/CLI (не частина продакшн-шляху запиту).
"""
from __future__ import annotations

import json
from pathlib import Path

from report_builder.classification.classifier import DocumentClassifier
from report_builder.core.schemas import EvalCase, EvalMetrics


class EvalCaseLoader:
    """Завантажує 10-20 (пізніше 30-50) еталонних справ з диску."""

    def load_all(self, eval_dir: Path) -> list[EvalCase]:
        cases: list[EvalCase] = []
        for case_file in sorted(eval_dir.glob("*.json")):
            raw = json.loads(case_file.read_text(encoding="utf-8"))
            cases.append(EvalCase.model_validate(raw))
        return cases


class EvalRunner:
    """Проганяє пайплайн на еталонних справах і рахує метрики з плану:
    точність класифікації, точність полів, пропуски знеособлення, recall@5
    аналогів (останнє — лише з Етапу 4).
    """

    def __init__(self, classifier: DocumentClassifier | None = None) -> None:
        self._classifier = classifier or DocumentClassifier()

    def run(self, cases: list[EvalCase]) -> EvalMetrics:
        classification_accuracy = self._run_classification(cases)
        field_extraction_accuracy = self._run_field_extraction(cases)
        anonymization_leak_count = self._run_anonymization_check(cases)

        return EvalMetrics(
            classification_accuracy=classification_accuracy,
            field_extraction_accuracy=field_extraction_accuracy,
            anonymization_leak_count=anonymization_leak_count,
            analog_recall_at_5=None,  # з'явиться разом з Етапом 4 (search)
        )

    def _run_classification(self, cases: list[EvalCase]) -> float:
        """Готово, коли класифікація на еталоні 95% і вище (Етап 1)."""
        raise NotImplementedError(
            "Потребує реального парсингу + класифікації (ще NotImplementedError "
            "у report_builder.parsing/report_builder.classification) — заглушка для CLI-каркасу."
        )

    def _run_field_extraction(self, cases: list[EvalCase]) -> float:
        """Готово, коли точність полів 90% і вище, вигаданих значень нуль (Етап 3)."""
        raise NotImplementedError("Потребує реального extraction (Етап 3).")

    def _run_anonymization_check(self, cases: list[EvalCase]) -> int:
        """Готово, коли пропусків чутливих даних немає або вони поодинокі (Етап 2)."""
        raise NotImplementedError("Потребує реального anonymization (Етап 2).")


def print_report(metrics: EvalMetrics) -> None:
    print(json.dumps(metrics.model_dump(), ensure_ascii=False, indent=2))
