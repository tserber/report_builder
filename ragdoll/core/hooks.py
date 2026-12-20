"""Спільний реєстр хуків — точка розширення без зміни коду основного пайплайну.

Будь-який модуль (agent, ingestion, anonymization...) може оголосити іменовані
точки ("хук-поінти") і дозволити зовнішньому коду підписатись на них:
додатковий крок, додаткова перевірка, видозміна даних перед/після кроку —
без правок усередині самого модуля.

Навмисно просто: без async, без пріоритетів, без скасування події. Якщо
знадобиться складніша поведінка (напр. хук може скасувати крок) — розширити
тут, а не городити власний механізм у кожному модулі.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable, TypeVar

T = TypeVar("T")

HookCallback = Callable[[T], T]


class HookRegistry:
    """Реєстр callback-ів, прив'язаних до іменованих точок (hook points)."""

    def __init__(self) -> None:
        self._hooks: dict[str, list[HookCallback[Any]]] = defaultdict(list)

    def register(self, hook_point: str, callback: HookCallback[Any]) -> None:
        """Підписує callback на іменовану точку, напр. "agent.after_search_analogs"."""
        self._hooks[hook_point].append(callback)

    def unregister(self, hook_point: str, callback: HookCallback[Any]) -> None:
        self._hooks[hook_point].remove(callback)

    def run(self, hook_point: str, value: T) -> T:
        """Прожогом проганяє всі зареєстровані callback-и, кожен отримує
        результат попереднього (ланцюжок трансформацій стану)."""
        for callback in self._hooks.get(hook_point, []):
            value = callback(value)
        return value

    def has_hooks(self, hook_point: str) -> bool:
        return bool(self._hooks.get(hook_point))
