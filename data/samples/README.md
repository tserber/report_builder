# data/samples — еталонні справи (Етап 0)

**Реальні еталонні справи сюди НЕ комітяться.** `.gitignore` виключає все в
цій папці, крім цього README і `example_case_001.json`. Причина: еталонні
справи — це реальні закриті справи клієнтів (план, Етап 0: "10-20 закритих
справ з файлами й готовими звітами"), а NDA (план, розділ "NDA") забороняє
тримати такі дані в git, навіть приватному.

## Що таке `example_case_001.json`

Це **повністю вигаданий приклад формату**, не реальна справа — показує
структуру `EvalCase` (`report_builder/core/schemas.py`) для тих, хто готує
реальний еталонний набір: вигадані ПІБ, адреса і значення ЄДРПОУ/ІПН лише
ілюструють, які саме дані `known_sensitive_values` мають перевірятися на
витік при знеособленні (`eval.metrics.count_leaked_sensitive_values`).

## Як додати реальну еталонну справу

1. Покладіть файли справи в окрему (git-ignored) підпапку тут або в
   `./data/cases/<case_id>/` локально на диску сервера.
2. Створіть `<case_id>.json` за зразком `example_case_001.json`:
   - `source_files` — шляхи до файлів справи;
   - `expected_document_types` — тип кожного файлу, визначений людиною;
   - `expected_fields` — правильні значення полів об'єкта
     (`ValuationRecord`), `source_page`/`source_document_id` де відомо;
   - `known_sensitive_values` — реальні чутливі значення з файлів (ПІБ,
     адреса, номери документів), які мають зникнути після знеособлення.
3. Запустіть `EvalCaseLoader().load_all(Path("./data/samples"))` і далі
   `EvalRunner().run(cases)` (`report_builder/eval/harness.py`) — поки
   впаде з `NotImplementedError`, доки `parsing`/`classification`/
   `anonymization`/`extraction` не перестануть бути заглушками (див.
   `report_builder/eval/CONTEXT.md`).
