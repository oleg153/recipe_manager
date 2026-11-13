"""Общие шрифты приложения.

Согласно ТЗ: базовый размер шрифта — в SCALE раз больше стандартного,
для числовых значений используется Consolas, для остального текста — Cambria.
"""

from __future__ import annotations

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication

TEXT_FAMILY = "Cambria"
NUMBER_FAMILY = "Consolas"
SCALE = 1.2


_base_size: float | None = None


def base_point_size() -> float:
    """Базовый размер шрифта: стандартный размер системы × SCALE.

    Значение вычисляется один раз (до установки шрифта приложения), иначе
    после apply_application_font масштаб применялся бы повторно.
    """
    global _base_size
    if _base_size is None:
        app = QApplication.instance()
        default_size = app.font().pointSizeF() if app else 10.0  # ty: ignore[unresolved-attribute]
        if default_size <= 0:
            default_size = 10.0
        _base_size = default_size * SCALE
    return _base_size


def apply_application_font(app: QApplication) -> None:
    size = base_point_size()
    font = QFont(TEXT_FAMILY)
    font.setPointSizeF(size)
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
