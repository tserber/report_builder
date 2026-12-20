# report_builder/eval — контекст для агента

Етап 0 плану — "обов'язковий": без еталону не видно, чи зміна коду щось
покращила. Не частина продакшн-шляху запиту, запускається окремо (CLI/скрипт,
TODO) після кожної зміни коду (Правило 6, docs/ARCHITECTURE.md).

- `harness.py`:
  - `EvalCaseLoader.load_all(eval_dir)` — читає `*.json` з `EvalCase`
    (report_builder.core.schemas) — **реалізовано**, але каталогу з реальними
    еталонними справами ще немає (`data/samples/` поки порожній, план вимагає
    10-20 закритих справ з відомою відповіддю).
  - `EvalRunner.run(cases) -> EvalMetrics` — рахує classification_accuracy,
    field_extraction_accuracy, anonymization_leak_count, analog_recall_at_5.
    Усі три приватні `_run_*` — `NotImplementedError`, бо залежать від
    реальних (не-заглушкових) `parsing`/`classification`/`anonymization`/
    `extraction`.
  - `print_report(metrics)` — просто друкує JSON, **реалізовано**.

## Залежності
Залежить від `core` і від `classification` (через конструктор `EvalRunner`,
решта модулів буде додано тим же шляхом коли їхні `NotImplementedError`
зникнуть).

## Нереалізовано / TODO
- Немає жодної реальної еталонної справи в `data/samples/` — зібрати
  10-20 закритих справ з файлами й готовими звітами (план, Етап 0).
- `_run_classification`/`_run_field_extraction`/`_run_anonymization_check` —
  чекають на реалізацію відповідних модулів, зараз лише фіксують контракт
  виклику.
- Немає CLI-входу (`python -m report_builder.eval` чи подібне) — лише класи.
- `analog_recall@5` з'явиться тільки з Етапом 4 (search).

**Увага:** НЕ запускати `EvalRunner.run` без реальних даних і реалізованих
модулів — зараз це гарантовано впаде на `NotImplementedError`. При появі
першого еталонного набору чи реалізації метрики — онови цей CONTEXT.md.
