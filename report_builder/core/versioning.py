"""Версіонування всього, що з часом змінюється під капотом системи:
промптів, LLM-моделей (через їхню назву/тег), Excel/Word-шаблонів,
таксономії класифікації документів, набору правил знеособлення.

Навіщо: коли оцінювач питає "чому цього разу звіт інший" або "чому поле
витягнулось не так, як минулого разу" — відповідь має бути в даних
(`DocumentClassification.prompt_version`, `ValuationRecord.
extraction_model_name`/`extraction_prompt_version`, `AnonymizedText.
ruleset_version`, `ReportResult.report_prompt_version` — див. `core/schemas.py`),
а не здогадкою. Це і є "версіонування до всього, що можна версіонувати".

Дизайн: один простий `VersionedRegistry[T]` для будь-якого типу артефакту.
Реєстрація йде по порядку (остання зареєстрована версія = latest); ніхто тут
не валідує семантику рядка версії ("v2" після "v1") — відповідальність
виклику реєструвати версії послідовно. Кожен модуль (classification,
extraction, anonymization, reporting) реєструє свою поточну версію(ї) у
власному файлі при імпорті, а не тут — `versioning.py` лише інфраструктура.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Generic, Protocol, TypeVar, runtime_checkable


@runtime_checkable
class _HasNameAndVersion(Protocol):
    name: str
    version: str


T = TypeVar("T", bound=_HasNameAndVersion)


class VersionedRegistry(Generic[T]):
    """Реєстр історії версій одного типу артефакту, ключований `item.name`."""

    def __init__(self) -> None:
        self._history: dict[str, list[T]] = {}

    def register(self, item: T) -> None:
        """Додає нову версію в кінець історії. Якщо версія з такою ж назвою
        артефакту вже зареєстрована з тим самим `version` — не перевіряється
        (дублікат можливий при повторному імпорті модуля; `get`/`latest`
        повернуть останній зареєстрований екземпляр, що на практиці
        ідентичний попередньому)."""
        self._history.setdefault(item.name, []).append(item)

    def get(self, name: str, version: str | None = None) -> T:
        versions = self._history.get(name)
        if not versions:
            raise KeyError(f"Немає зареєстрованих версій артефакту '{name}'")
        if version is None:
            return versions[-1]
        for item in versions:
            if item.version == version:
                return item
        raise KeyError(f"Версія '{version}' не зареєстрована для артефакту '{name}'")

    def latest_version(self, name: str) -> str:
        return self.get(name).version

    def history(self, name: str) -> list[T]:
        return list(self._history.get(name, []))

    def all_names(self) -> list[str]:
        return list(self._history.keys())


@dataclass(frozen=True)
class PromptVersion:
    """Одна версія одного промпту. `template` — повний текст, який реально
    йде в модель (або будується з нього), не опис намірів."""

    name: str
    version: str
    template: str
    notes: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass(frozen=True)
class ClassificationTaxonomyVersion:
    """Версія списку типів документів (план, Етап 1: "Список типів
    складається після прогону сотні реальних файлів, а не з голови")."""

    name: str
    version: str
    document_types: tuple[str, ...]
    notes: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass(frozen=True)
class AnonymizationRulesetVersion:
    """Версія набору правил знеособлення (regex-патерни + склад шарів
    Presidio/Qwen). Не містить самих правил — вони лишаються в коді модуля;
    тут лише версія-мітка для провенансу (`AnonymizedText.ruleset_version`)."""

    name: str
    version: str
    notes: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass(frozen=True)
class ExcelTemplateVersion:
    """Версія Excel-шаблону розрахунку (план, Ризики: "Excel-шаблони
    змінюються... правка шаблону не повинна ламати систему"). `file_path`
    навмисно опціональний (None, доки реальних шаблонів ще немає) —
    реєструється заздалегідь, щоб версія була частиною контракту, перш ніж
    з'являться самі файли."""

    name: str
    version: str
    file_path: str | None = None
    notes: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass(frozen=True)
class WordTemplateVersion:
    """Версія Word-шаблону звіту (docxtpl). Так само опціональний `file_path`
    до появи реальних шаблонів компанії."""

    name: str
    version: str
    file_path: str | None = None
    notes: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)


# Глобальні реєстри-синглтони — один на тип артефакту, спільний для всього
# процесу. Кожен модуль реєструє свої версії при імпорті (module-level
# виклик `*_registry.register(...)` у відповідному файлі), а не тут.
prompt_registry: VersionedRegistry[PromptVersion] = VersionedRegistry()
classification_taxonomy_registry: VersionedRegistry[ClassificationTaxonomyVersion] = VersionedRegistry()
anonymization_ruleset_registry: VersionedRegistry[AnonymizationRulesetVersion] = VersionedRegistry()
excel_template_registry: VersionedRegistry[ExcelTemplateVersion] = VersionedRegistry()
word_template_registry: VersionedRegistry[WordTemplateVersion] = VersionedRegistry()
