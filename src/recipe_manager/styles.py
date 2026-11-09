"""Общие шрифты приложения.

Согласно ТЗ: базовый размер шрифта — в 1.5 раза больше стандартного,
для числовых значений используется Consolas, для остального текста — Cambria.
"""

from __future__ import annotations

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication

TEXT_FAMILY = "Cambria"
NUMBER_FAMILY = "Consolas"
SCALE = 1.0


def base_point_size() -> float:
    app = QApplication.instance()
    default_size = app.font().pointSizeF() if app else 10.0  # ty: ignore[unresolved-attribute]
    if default_size <= 0:
        default_size = 10.0
    return default_size * SCALE


def apply_application_font(app: QApplication) -> None:
    """

    :rtype: None
    """
    size = app.font().pointSizeF()
    if size <= 0:
        size = 10.0
    font = QFont(TEXT_FAMILY)
    font.setPointSizeF(size * SCALE)
    app.setFont(font)


def text_font(bold: bool = False, italic: bool = False) -> QFont:
    f = QFont(TEXT_FAMILY)
    f.setPointSizeF(base_point_size())
    f.setBold(bold)
    f.setItalic(italic)
    return f


def number_font(bold: bool = False) -> QFont:
    f = QFont(NUMBER_FAMILY)
    f.setPointSizeF(base_point_size())
    f.setBold(bold)
    return f
