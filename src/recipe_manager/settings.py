"""Обёртка над QSettings для пользовательских настроек приложения."""
from __future__ import annotations

from PyQt6.QtCore import QSettings

ORG_NAME = "RecipeManagerApp"
APP_NAME = "RecipeManager"

DEFAULT_YIELD_DECIMALS = 1
DEFAULT_QTY_DECIMALS = 2


def get_settings() -> QSettings:
    return QSettings(ORG_NAME, APP_NAME)


def get_filter_text() -> str:
    return get_settings().value("filter/text", "", type=str)


def set_filter_text(value: str) -> None:
    get_settings().setValue("filter/text", value)


def get_filter_and_mode() -> bool:
    return get_settings().value("filter/and_mode", False, type=bool)


def set_filter_and_mode(value: bool) -> None:
    get_settings().setValue("filter/and_mode", value)


def get_yield_decimals() -> int:
    return int(get_settings().value("format/yield_decimals", DEFAULT_YIELD_DECIMALS, type=int))


def set_yield_decimals(value: int) -> None:
    get_settings().setValue("format/yield_decimals", int(value))


def get_portions_decimals() -> int:
    return int(get_settings().value("format/portions_decimals", DEFAULT_QTY_DECIMALS, type=int))


def set_portions_decimals(value: int) -> None:
    get_settings().setValue("format/portions_decimals", int(value))
