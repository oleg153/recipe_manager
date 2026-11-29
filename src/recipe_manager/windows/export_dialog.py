"""Окно экспорта рецепта в текст или HTML."""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QMessageBox,
    QVBoxLayout,
)

from ..export import render_html, render_text
from ..models import Recipe
from ..settings import get_portions_decimals
from ..styles import number_font, text_font

FORMAT_TEXT = "Текст"
FORMAT_HTML = "HTML"


class ExportWindow(QDialog):
    def __init__(self, recipe: Recipe, parent=None):
        super().__init__(parent)
        self.recipe = recipe
        self.setWindowTitle(f"Экспорт рецепта — {recipe.name}")
        self.setFont(text_font())

        self.format_combo = QComboBox()
        self.format_combo.setFont(text_font())
        self.format_combo.addItems([FORMAT_TEXT, FORMAT_HTML])

        self.yield_spin = QDoubleSpinBox()
        self.yield_spin.setFont(number_font())
        self.yield_spin.setDecimals(3)
        self.yield_spin.setRange(0.0, 10_000_000.0)
        self.yield_spin.setValue(recipe.sum_product_quantity())

        self.only_products_check = QCheckBox("Только продукты")
        self.only_products_check.setFont(text_font())

        form = QFormLayout()
        form.addRow("Формат:", self.format_combo)
        form.addRow("Нужный выход (сумма продуктов):", self.yield_spin)
        form.addRow(self.only_products_check)

        buttons = QDialogButtonBox()
        export_btn = buttons.addButton("Экспорт", QDialogButtonBox.ButtonRole.AcceptRole)
        cancel_btn = buttons.addButton("Отмена", QDialogButtonBox.ButtonRole.RejectRole)
        export_btn.clicked.connect(self._do_export)  # ty: ignore[unresolved-attribute]
        cancel_btn.clicked.connect(self.reject)  # ty: ignore[unresolved-attribute]

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def _do_export(self) -> None:
        fmt = self.format_combo.currentText()
        only_products = self.only_products_check.isChecked()
        desired_yield = self.yield_spin.value()
        decimals = get_portions_decimals()

        if fmt == FORMAT_TEXT:
            content = render_text(self.recipe, desired_yield, self.recipe.portions, only_products, decimals)
            ext = "txt"
            file_filter = "Текстовые файлы (*.txt)"
        else:
            content = render_html(self.recipe, desired_yield, only_products, decimals)
            ext = "html"
            file_filter = "HTML файлы (*.html)"

        default_name = f"{self.recipe.name}.{ext}"
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить экспорт", default_name, file_filter)
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{exc}")
            return

        QMessageBox.information(self, "Экспорт завершён", f"Рецепт сохранён в файл:\n{path}")
        self.accept()
