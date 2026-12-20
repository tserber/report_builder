# report_builder/calculation — контекст для агента

Частина шару 5 "Інтерфейс і результат" (Етап 5). **Створено як плейсхолдер
навмисно** — конкретні класи/мапінги полів буде дописано, коли з'являться
реальні Excel-шаблони компанії (план: відкрите питання "Які Excel-шаблони
існують і чи мають вони стабільну структуру?"). Інтерфейс (`fill_template`)
уже зафіксований, щоб `agent` не чекав на шаблони.

- `excel_writer.py` — `ExcelTemplateWriter.fill_template(request:
  CalculationRequest) -> CalculationResult`. Правило 2/5 (докладно в
  `docs/ARCHITECTURE.md`): Python пише лише в **іменовані клітинки**, ніколи
  в адреси типу `B12`, формули рахує сам Excel. `_load_template`,
  `_write_named_cells`, `_verify_with_libreoffice` — усі `NotImplementedError`.

## Залежності
Залежить від `core`. Викликається з `agent`.

## Нереалізовано / TODO
- Немає жодного реального Excel-шаблону і реєстру `template_id -> шлях` —
  **блокер для всього модуля**, чекає на дані від автора проєкту.
- `_write_named_cells` — мапінг `ValuationRecord` на іменовані клітинки;
  має кидати `TemplateFieldMismatchError` (з `core.exceptions`), якщо
  очікуваної іменованої клітинки в шаблоні немає.
- `_verify_with_libreoffice` — перерахунок headless і звірка з
  `CalculationIntegrityError` при розбіжності.

**Увага:** щойно з'являться реальні шаблони — замінити плейсхолдери
реальними класами/мапінгом і одразу оновити цей CONTEXT.md.
