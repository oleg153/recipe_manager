"""Виджет для редактирования произвольного набора тегов."""
from __future__ import annotations

from typing import List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..styles import text_font


class TagEditor(QWidget):
    """Поле ввода нового тега + список уже добавленных тегов с удалением."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)

        self._input = QLineEdit()
        self._input.setFont(text_font())
        self._input.setPlaceholderText("Введите тег и нажмите Enter…")
        self._input.returnPressed.connect(self._add_from_input)

        add_btn = QPushButton("Добавить тег")
        add_btn.setFont(text_font())
        add_btn.clicked.connect(self._add_from_input)

        input_row = QHBoxLayout()
        input_row.addWidget(self._input)
        input_row.addWidget(add_btn)

        self._list = QListWidget()
        self._list.setFont(text_font())
        self._list.setFlow(QListWidget.Flow.LeftToRight)
        self._list.setWrapping(True)
        self._list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._list.setMaximumHeight(90)
        self._list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)

        remove_btn = QPushButton("Удалить выбранный тег")
        remove_btn.setFont(text_font())
        remove_btn.clicked.connect(self._remove_selected)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(input_row)
        layout.addWidget(self._list)
        layout.addWidget(remove_btn)

    def _add_from_input(self) -> None:
        text = self._input.text().strip()
        if not text:
            return
        existing = {self._list.item(i).text().lower() for i in range(self._list.count())}
        if text.lower() not in existing:
            self._list.addItem(QListWidgetItem(text))
        self._input.clear()

    def _remove_selected(self) -> None:
        for item in self._list.selectedItems():
            self._list.takeItem(self._list.row(item))

    def tags(self) -> List[str]:
        return [self._list.item(i).text() for i in range(self._list.count())]

    def set_tags(self, tags: List[str]) -> None:
        self._list.clear()
        for t in tags:
            self._list.addItem(QListWidgetItem(t))
