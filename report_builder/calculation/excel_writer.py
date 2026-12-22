"""Заповнення Excel-шаблону: Python пише лише в іменовані клітинки, формули
рахує Excel (Правило 2: LLM/Python ніколи не рахує вартість сам).

Навмисно плейсхолдер: конкретні імена клітинок/аркушів з'являться лише після
того, як будуть надані реальні Excel-шаблони компанії (план, відкрите
питання "Які Excel-шаблони існують і чи мають вони стабільну структуру?").
Інтерфейс (`fill_template`) уже зафіксований, щоб `agent` міг на нього
покладатися до появи шаблонів.
"""
from __future__ import annotations

from report_builder.core.schemas import CalculationRequest, CalculationResult
from report_builder.core.versioning import excel_template_registry

# NOTE: _write_named_cells буде кидати report_builder.core.exceptions.TemplateFieldMismatchError
# щойно з'явиться реальний мапінг полів на іменовані клітинки.
#
# Версії Excel-шаблонів (ExcelTemplateVersion) реєструються в
# excel_template_registry за ключем = template_id, коли з'являться реальні
# .xlsx-файли (напр. у _load_template поруч із реєстром шляхів). Тут цей
# модуль НІЧОГО не реєструє сам — немає жодного реального шаблону, який можна
# було б версіонувати чесно.


class ExcelTemplateWriter:
    """Пише ValuationRecord + підтверджені аналоги в іменовані клітинки шаблону.

    Для перевірки значень LibreOffice headless має перераховувати файл
    (`_verify_with_libreoffice`) — поки точка розширення.
    """

    def fill_template(self, request: CalculationRequest) -> CalculationResult:
        workbook_path = self._load_template(request.template_id)
        self._write_named_cells(workbook_path, request)
        final_value = self._verify_with_libreoffice(workbook_path)
        return CalculationResult(
            case_id=request.case_id,
            filled_workbook_path=str(workbook_path),
            final_value=final_value,
            template_version=self._resolve_template_version(request.template_id),
        )

    def _resolve_template_version(self, template_id: str) -> str | None:
        """Провенанс (core.versioning.excel_template_registry). None, доки
        жоден реальний шаблон не зареєстрований під цим template_id —
        навмисно не падає, бо відсутність версії тут не є помилкою, лише
        відсутністю даних."""
        try:
            return excel_template_registry.get(template_id).version
        except KeyError:
            return None

    def _load_template(self, template_id: str) -> str:
        """Точка розширення: реєстр шаблонів (template_id -> шлях до .xlsx).

        Поки немає жодного реального шаблону — див. відкрите питання в плані.
        """
        raise NotImplementedError(
            f"Реєстр Excel-шаблонів ще не заповнений (template_id={template_id}). "
            "Додати, коли компанія надасть реальні .xlsx з іменованими клітинками."
        )

    def _write_named_cells(self, workbook_path: str, request: CalculationRequest) -> None:
        """Точка розширення: openpyxl, запис за іменами клітинок (не адресами
        типу B12 — Ризик з плану: "правка шаблону не повинна ламати систему").

        Мапінг {field_name -> named_range} з'явиться разом зі шаблонами і буде
        кидати TemplateFieldMismatchError, якщо іменованої клітинки немає.
        """
        raise NotImplementedError(
            "Мапінг полів ValuationRecord на іменовані клітинки ще не визначений."
        )

    def _verify_with_libreoffice(self, workbook_path: str) -> float | None:
        """Точка розширення: перерахунок файлу через LibreOffice headless і
        звірка з очікуваним значенням (CalculationIntegrityError при розбіжності)."""
        raise NotImplementedError("Перевірка через LibreOffice headless ще не підключена.")
