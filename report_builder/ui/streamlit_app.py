"""Streamlit — інтерфейс для оцінювача (план, Етап 6 і розділ "Стек агента":
"Інтерфейс: Streamlit на старт").

Як і `bot.py`, цей файл НЕ імпортує жоден інший `report_builder.*` модуль
напряму — лише HTTP-виклики до `report_builder.api` (Правило "єдина точка
входу", docs/ARCHITECTURE.md розділ 3.12). Код, моделі й промпти від
оцінювача сховані — він бачить лише кнопки, таблиці й посилання на джерела.

Запуск (коли буде підключено): `streamlit run report_builder/ui/streamlit_app.py`.
Жодного разу не запускалось.
"""
from __future__ import annotations

from typing import Any

import httpx
import streamlit as st

from report_builder.core.config import get_settings

st.set_page_config(page_title="Report Builder — асистент оцінювача", layout="wide")

_settings = get_settings()


def _api_get(path: str, **kwargs: Any) -> httpx.Response:
    return httpx.get(f"{_settings.api_base_url}{path}", timeout=30.0, **kwargs)


def _api_post(path: str, **kwargs: Any) -> httpx.Response:
    return httpx.post(f"{_settings.api_base_url}{path}", timeout=30.0, **kwargs)


def _init_session_state() -> None:
    st.session_state.setdefault("case_id", None)
    st.session_state.setdefault("case_label", "")
    st.session_state.setdefault("free_text_query", "")


def render_sidebar() -> None:
    """Крок 1 плану: створення справи. Сайдбар лишається видимим на кожному кроці."""
    with st.sidebar:
        st.header("Справа")
        case_label = st.text_input("Назва справи (адреса/клієнт)", value=st.session_state["case_label"])
        task_text = st.text_area("Задача звичайними словами", placeholder='напр. "оцінка квартири для банку"')
        if st.button("Нова справа", type="primary"):
            st.session_state["case_label"] = case_label
            st.session_state["free_text_query"] = task_text
            _create_case(case_label, task_text)

        if st.session_state["case_id"]:
            st.caption(f"Поточна справа: `{st.session_state['case_id']}`")
            if st.button("Пошук по старих справах"):
                st.session_state["show_search"] = True


def _create_case(case_label: str, task_text: str) -> None:
    """Точка розширення: поки що немає окремого ендпоінта "створити справу" —
    справа фактично з'являється після першого завантаженого файлу
    (`POST /cases/{case_label}/documents`, див. report_builder/api/app.py).
    Тут лише зберігаємо назву в стані сесії до першого upload."""
    st.session_state["case_id"] = None
    st.info("Справу буде створено після завантаження першого файлу нижче.")


def render_upload_tab() -> None:
    """Крок 1 плану: перетягування файлів справи впереміш."""
    st.subheader("Завантаження файлів")
    uploaded_files = st.file_uploader(
        "Техпаспорт, витяг, договір, фото, рахунки — можна впереміш",
        accept_multiple_files=True,
    )
    if uploaded_files and st.button("Завантажити у справу"):
        for uploaded_file in uploaded_files:
            _upload_single_file(uploaded_file)


def _upload_single_file(uploaded_file: Any) -> None:
    case_label = st.session_state["case_label"] or "unsorted"
    try:
        response = _api_post(
            f"/cases/{case_label}/documents",
            files={"file": (uploaded_file.name, uploaded_file.getvalue())},
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        # Очікувано зараз: /cases/{case_label}/documents ще NotImplementedError
        # на боці API (report_builder/api/app.py) — показуємо помилку, не падаємо.
        st.error(f"Не вдалося завантажити {uploaded_file.name}: {exc}")


def render_classification_tab() -> None:
    """Крок 2-3 плану: класифікація і групування (автоматично, видимо)."""
    st.subheader("Класифікація документів")
    st.caption("Файли з низькою впевненістю підсвічуються для ручної перевірки.")
    raise NotImplementedError(
        "Отримання списку документів справи зі статусами класифікації ще не "
        "реалізоване — немає ендпоінта GET /cases/{case_id}/documents в api/app.py."
    )


def render_fields_tab() -> None:
    """Крок 3 плану: редагована таблиця полів об'єкта з посиланням на джерело."""
    st.subheader("Поля об'єкта")
    raise NotImplementedError(
        "Редагована таблиця ValuationRecord (st.data_editor) з посиланням "
        "'файл, стор. N' на кожне поле ще не підключена до GET /cases/{case_id}/state."
    )


def render_analogs_tab() -> None:
    """Крок 4 плану: таблиця знайдених аналогів з чекбоксами підтвердження."""
    st.subheader("Аналоги")
    raise NotImplementedError(
        "Таблиця candidate_analogs (з інтерфейсного payload `interrupt()` агента, "
        "report_builder/agent/graph.py) з чекбоксами й кнопкою "
        "POST /cases/{case_id}/confirm-analogs ще не підключена."
    )


def render_calculation_tab() -> None:
    """Крок 5 плану: вибір/підтвердження Excel-шаблону і розрахунок."""
    st.subheader("Шаблон і розрахунок")
    raise NotImplementedError(
        "Вибір шаблону, підтвердження і завантаження заповненого .xlsx ще не "
        "підключені (чекає на report_builder/calculation, яке само ще плейсхолдер)."
    )


def render_report_tab() -> None:
    """Крок 6 плану: готовий Word-звіт для скачування + перевірка перед здачею."""
    st.subheader("Звіт")
    if st.button("Перевірити звіт"):
        raise NotImplementedError(
            "Виклик перевірки звіту (каталог функцій: 'Перевірка звіту перед "
            "здачею') ще не має свого ендпоінта в api/app.py."
        )
    raise NotImplementedError(
        "Завантаження готового .docx (report_builder/reporting, теж плейсхолдер) "
        "ще не підключене."
    )


def main() -> None:  # pragma: no cover - точка входу streamlit-процесу
    _init_session_state()
    render_sidebar()

    tabs = st.tabs(["Файли", "Класифікація", "Поля об'єкта", "Аналоги", "Розрахунок", "Звіт"])
    with tabs[0]:
        render_upload_tab()
    with tabs[1]:
        _safe_render(render_classification_tab)
    with tabs[2]:
        _safe_render(render_fields_tab)
    with tabs[3]:
        _safe_render(render_analogs_tab)
    with tabs[4]:
        _safe_render(render_calculation_tab)
    with tabs[5]:
        _safe_render(render_report_tab)


def _safe_render(render_fn: Any) -> None:
    """Показує NotImplementedError як звичайне повідомлення в UI, а не падає
    в консоль — так кістяк можна погортати вручну й побачити, що саме ще не
    підключено, без краху всього застосунку."""
    try:
        render_fn()
    except NotImplementedError as exc:
        st.warning(f"Ще не реалізовано: {exc}")


if __name__ == "__main__":  # pragma: no cover
    main()
