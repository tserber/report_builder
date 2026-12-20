"""Еталонний набір і метрики (Етап 0 — "обов'язковий", без нього не видно,
чи стало краще, план, Правило 6: "Кожна зміна заміряється до і після").

Запускається окремим скриптом/CLI (не частина продакшн-шляху запиту).

На відміну від попередньої версії (`_run_*` одразу кидали
`NotImplementedError` як заглушку), тут — реальна оркестрація через живі
модулі (`parsing`, `classification`, `anonymization`) і реальні формули з
`eval.metrics`. `NotImplementedError` тепер спливає природно знизу (з
`DoclingParser._to_blocks`, `DocumentClassifier._call_model` тощо), а не
вигадується тут штучно — так само, як і в решті кодової бази.
"""
from __future__ import annotations

import json
from pathlib import Path

from report_builder.classification.classifier import DocumentClassifier
from report_builder.core.schemas import DocumentType, EvalCase, EvalMetrics
from report_builder.eval import metrics as eval_metrics
from report_builder.parsing.docling_parser import DoclingParser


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
    аналогів (останнє — лише з Етапу 4, тут завжди None).
    """

    def __init__(self, classifier: DocumentClassifier | None = None, parser: DoclingParser | None = None) -> None:
        self._classifier = classifier or DocumentClassifier()
        self._parser = parser or DoclingParser()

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
        """Готово, коли середнє по справах 95% і вище (Етап 1).

        Викликає реальний `DoclingParser.parse` + `DocumentClassifier.classify`
        для кожного файлу — поки обидва мають `NotImplementedError` всередині
        (мапінг Docling, виклик Ollama), цей метод впаде з тим самим
        винятком, що й прямий виклик цих модулів. Це очікувано: еталон не
        може виміряти те, чого ще не існує.
        """
        per_case_scores: list[float] = []
        for case in cases:
            predicted: dict[str, DocumentType] = {}
            for file_name in case.source_files:
                parsed = self._parser.parse(document_id=file_name, file_path=Path(file_name))
                classification = self._classifier.classify(parsed, original_filename=file_name)
                predicted[file_name] = classification.document_type
            per_case_scores.append(
                eval_metrics.classification_accuracy(predicted, case.expected_document_types)
            )
        return sum(per_case_scores) / len(per_case_scores) if per_case_scores else 0.0

    def _run_field_extraction(self, cases: list[EvalCase]) -> float:
        """Готово, коли точність полів 90% і вище, вигаданих значень нуль (Етап 3).

        Формула підрахунку вже реалізована й перевірена логічно —
        `eval_metrics.field_extraction_accuracy(predicted, expected)`.
        Виклик тут навмисно НЕ підставляє фіктивний `predicted` — чесний
        `NotImplementedError`, бо живого пайплайна `anonymization ->
        extraction` над кожною справою ще немає (обидва модулі самі ще
        частково `NotImplementedError`). Коли пайплайн з'явиться, замінити
        тіло цього методу на цикл `predicted = extractor.extract(...)` +
        `eval_metrics.field_extraction_accuracy(predicted, case.expected_fields)`,
        за зразком `_run_classification` вище.
        """
        raise NotImplementedError(
            "Немає живого пайплайна anonymization -> extraction для прогону по "
            "еталонних справах; формула підрахунку (eval.metrics."
            "field_extraction_accuracy) вже готова й чекає на предикти."
        )

    def _run_anonymization_check(self, cases: list[EvalCase]) -> int:
        """Готово, коли сума пропусків по всіх справах 0 або поодинока (Етап 2).

        Формула підрахунку вже реалізована —
        `eval_metrics.count_leaked_sensitive_values(anonymized_text,
        known_sensitive_values)`. Живого виклику `Anonymizer` над справами
        тут ще немає (сам він частково `NotImplementedError`: Presidio/
        Qwen-шари) — чесний `NotImplementedError` замість вдаваного нуля.
        """
        raise NotImplementedError(
            "Немає живого виклику Anonymizer для прогону по еталонних справах; "
            "формула підрахунку (eval.metrics.count_leaked_sensitive_values) "
            "вже готова й чекає на реальний знеособлений текст."
        )


def print_report(metrics: EvalMetrics) -> None:
    print(json.dumps(metrics.model_dump(), ensure_ascii=False, indent=2))
