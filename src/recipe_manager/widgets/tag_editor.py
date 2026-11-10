"""Виджет для редактирования произвольного набора тегов."""

from __future__ import annotations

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

        add_btn = QPushButton("+")
        add_btn.setFont(text_font())
        add_btn.clicked.connect(self._add_from_input)

        input_row = QHBoxLayout()
        input_row.addWidget(self._input, 9)
        input_row.addWidget(add_btn, 1)

        self._list = QListWidget()
        self._list.setFont(text_font())
        self._list.setFlow(QListWidget.Flow.LeftToRight)
        self._list.setWrapping(True)
        self._list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._list.setMaximumHeight(90)
        self._list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)

        remove_btn = QPushButton("-")
        remove_btn.setFont(text_font())
        remove_btn.clicked.connect(self._remove_selected)

        tags_row = QHBoxLayout()
        tags_row.addWidget(self._list, 9)
        tags_row.addWidget(remove_btn, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(input_row)
        layout.addLayout(tags_row)
        # layout.addWidget(self._list)
        # layout.addWidget(remove_btn)

    def _add_from_input(self) -> None:
        text = self._input.text().strip()
        if not text:
            return
        existing = {
            self._list.item(i).text().lower()  # ty: ignore[unresolved-attribute]
            for i in range(self._list.count())  # ty: ignore[unresolved-attribute]
        }
        if text.lower() not in existing:
            self._list.addItem(QListWidgetItem(text))
        self._input.clear()

    def _remove_selected(self) -> None:
        for item in self._list.selectedItems():
            self._list.takeItem(self._list.row(item))

    def tags(self) -> list[str]:
        return [self._list.item(i).text() for i in range(self._list.count())]  # ty: ignore[unresolved-attribute]

    def set_tags(self, tags: list[str]) -> None:
        self._list.clear()
        for t in tags:
            self._list.addItem(QListWidgetItem(t))
