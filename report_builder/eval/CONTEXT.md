# report_builder/eval — контекст для агента

Етап 0 плану — "обов'язковий": без еталону не видно, чи зміна коду щось
покращила. Не частина продакшн-шляху запиту, запускається окремо (CLI/скрипт,
TODO) після кожної зміни коду (Правило 6, docs/ARCHITECTURE.md).

**Оновлено 20.12.2026** за рев'ю плану впровадження (закриває пункт "Еталонні
справи в data/samples/ і самі метрики"):

- `metrics.py` — **реалізовані** чисті формули метрик, незалежні від
  пайплайна: `classification_accuracy`, `field_extraction_accuracy`,
  `fabricated_field_count` (ловить саме порушення Правила 2 — вигадані
  значення там, де еталон каже None), `count_leaked_sensitive_values`
  (substring-перевірка знеособлення). Використовує
  `core.schemas.VALUATION_RECORD_FIELD_NAMES` (спільне з
  `storage.repository.CaseRepository.save_fields`), а не власний дубльований
  список полів.
- `harness.py`:
  - `EvalCaseLoader.load_all(eval_dir)` — читає `*.json` з `EvalCase`
    (ragdoll.core.schemas) — **реалізовано й перевірено** на
    `data/samples/example_case_001.json`.
  - `EvalRunner._run_classification` — **реальна оркестрація**: викликає
    живі `DoclingParser.parse` + `DocumentClassifier.classify` для кожного
    файлу і агрегує через `metrics.classification_accuracy`. Впаде з
    `NotImplementedError`, що природно спливає з цих модулів (мапінг
    Docling, виклик Ollama), поки вони самі заглушки — це очікувано, не баг.
  - `EvalRunner._run_field_extraction`/`_run_anonymization_check` —
    формули підрахунку готові (`metrics.field_extraction_accuracy`,
    `metrics.count_leaked_sensitive_values`), але живого виклику
    `anonymization`/`extraction` над справами ще немає — чесний
    `NotImplementedError` з поясненням, що саме підставити, коли ці модулі
    перестануть бути заглушками (НЕ фіктивне значення типу "завжди 1.0").
  - `print_report(metrics)` — друкує JSON, **реалізовано**.
- `EvalCase` (у `core/schemas.py`) отримав нове поле `known_sensitive_values:
  list[str]` — реальні чутливі значення з сирих файлів для перевірки витоку.

## Дані

`data/samples/` містить лише `README.md` і `example_case_001.json`
(повністю вигаданий приклад формату) — усе інше в цій папці виключене з git
через `.gitignore` (реальні еталонні справи — це реальні дані клієнтів, NDA
забороняє комітити їх). Дивись `data/samples/README.md` для інструкції, як
додати реальну еталонну справу локально.

## Залежності
Залежить від `core`, `classification`, `parsing`.

## Нереалізовано / TODO
- Немає реальних еталонних справ (окрім синтетичного прикладу) — зібрати
  10-20 закритих справ локально (план, Етап 0), не комітити їх.
- `_run_classification` впаде одразу, щойно торкнеться `NotImplementedError`
  у `parsing`/`classification` — коли ці модулі запрацюють, цей метод уже
  готовий рахувати реальну точність без змін.
- `_run_field_extraction`/`_run_anonymization_check` — ще немає живої
  оркестрації `anonymization -> extraction`, лише формули підрахунку.
- Немає CLI-входу (`python -m report_builder.eval` чи подібне) — лише класи.
- `analog_recall@5` з'явиться тільки з Етапом 4 (search).

**Увага:** НЕ запускати `EvalRunner.run` на реальних справах без реалізації
відповідних модулів — зараз це гарантовано впаде на `NotImplementedError`.
При зміні формул метрик чи контракту `EvalCase` — онови цей CONTEXT.md.
