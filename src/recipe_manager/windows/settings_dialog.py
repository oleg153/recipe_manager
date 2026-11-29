"""Окно настроек приложения."""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from ..db import Database
from ..settings import (
    get_portions_decimals,
    get_yield_decimals,
    set_portions_decimals,
    set_yield_decimals,
)
from ..styles import text_font


class SettingsWindow(QDialog):
    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Настройки")
        self.setFont(text_font())

        self.yield_decimals_spin = QSpinBox()
        self.yield_decimals_spin.setFont(text_font())
        self.yield_decimals_spin.setRange(0, 6)
        self.yield_decimals_spin.setValue(get_yield_decimals())

        self.qty_decimals_spin = QSpinBox()
        self.qty_decimals_spin.setFont(text_font())
        self.qty_decimals_spin.setRange(0, 6)
        self.qty_decimals_spin.setValue(get_portions_decimals())

        form = QFormLayout()
        form.addRow("Знаков после запятой для выхода рецепта:", self.yield_decimals_spin)
        form.addRow("Знаков после запятой для количества продуктов:", self.qty_decimals_spin)

        format_group = QGroupBox("Формат чисел")
        format_group.setFont(text_font(bold=True))
        format_group.setLayout(form)

        cleanup_btn = QPushButton("Очистить осиротевшие изображения")
        cleanup_btn.setFont(text_font())
        cleanup_btn.clicked.connect(self._cleanup_orphans)

        maint_group = QGroupBox("Обслуживание базы данных")
        maint_group.setFont(text_font(bold=True))
        maint_layout = QVBoxLayout()
        maint_layout.addWidget(cleanup_btn)
        maint_group.setLayout(maint_layout)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("ОК")  # ty: ignore[unresolved-attribute]
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")  # ty: ignore[unresolved-attribute]
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(format_group)
        layout.addWidget(maint_group)
        layout.addWidget(buttons)

    def _cleanup_orphans(self) -> None:
        count = self.db.cleanup_orphan_images()
        QMessageBox.information(
            self,
            "Очистка изображений",
            f"Удалено осиротевших изображений: {count}",
        )

    def _on_accept(self) -> None:
        set_yield_decimals(self.yield_decimals_spin.value())
        set_portions_decimals(self.qty_decimals_spin.value())
        self.accept()
