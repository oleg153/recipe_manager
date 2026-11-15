"""Markdown-метка на базе QMLabel из библиотеки QMarkdownWidget.

QMLabel — это QLabel, который превращает markdown в HTML (markdown-it-py)
и показывает его средствами Qt rich text. Ограничения, которые закрывает
этот подкласс:

* QMLabel создаёт MarkdownIt() без таблиц — включаем правило «table»;
* QLabel не принимает CSS документа, а Qt rich text понимает лишь его
  подмножество — шрифт чисел (Consolas), рамки и ширины колонок таблиц
  добавляются атрибутами HTML после рендеринга;
* QMLabel не прокручивается — окно оборачивает метку в QScrollArea.
"""

from __future__ import annotations

import re

from markdown_it import MarkdownIt
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QWidget

# from PyQt6.QtWidgets import QWidget
from QMarkdownWidget import QMLabel

from ..styles import NUMBER_FAMILY, text_font

# Ширины 4 колонок таблицы продуктов (Продукт | Кол-во | Ед. изм. | Комментарий).
COLUMN_WIDTHS = ("38%", "16%", "14%", "32%")

_TABLE_RE = re.compile(r"<table>")
_CELL_RE = re.compile(r"<(?P<tag>th|td)(?P<attrs>[^>]*)>")
_CODE_RE = re.compile(r"<code>")


def decorate_html(html: str) -> str:
    """Добавляет к HTML атрибуты, понятные Qt rich text."""
    html = _TABLE_RE.sub(
        '<table width="100%" border="1" cellspacing="0" cellpadding="5">', html
    )
    html = _CODE_RE.sub(f"<code style=\"font-family:'{NUMBER_FAMILY}';\">", html)

    counter = {"i": 0}

    def cell(match: re.Match) -> str:
        # В таблице продуктов всегда 4 колонки, ячейки идут по порядку.
        width = COLUMN_WIDTHS[counter["i"] % len(COLUMN_WIDTHS)]
        counter["i"] += 1
        attrs = match.group("attrs")
        if 'style="' in attrs:
            attrs = attrs.replace('style="', f'style="width:{width};', 1)
        else:
            attrs += f' style="width:{width};"'
        return f"<{match.group('tag')}{attrs}>"

    return _CELL_RE.sub(cell, html)


class RecipeMarkdownLabel(QMLabel):
    def __init__(self, parent: QWidget | None = None):
        super().__init__("", parent)
        self._md = MarkdownIt("commonmark").enable("table")
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setFont(text_font())  # QMLabel ставит Arial 12 — переопределяем
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#222222"))
        self.setPalette(palette)
        self.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.setMargin(16)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

    def setMarkdown(self, text: str) -> None:
        self.setText(decorate_html(self._md.render(text)))
