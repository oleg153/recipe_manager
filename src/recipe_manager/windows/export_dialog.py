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
    QSpinBox,
    QVBoxLayout,
)

from ..docs_generator import render_recipe_html, render_recipe_md, render_recipe_txt
from ..models import Recipe
from ..settings import get_portions_decimals, get_yield_decimals
from ..styles import number_font, text_font

FORMAT_TEXT = "Текст"
FORMAT_MD = "MD"
FORMAT_HTML = "HTML"


class ExportWindow(QDialog):
    def __init__(self, recipe: Recipe, parent=None):
        super().__init__(parent)
        self.recipe = recipe
        self.setWindowTitle(f"Экспорт рецепта — {recipe.name}")
        self.setFont(text_font())

        self.format_combo = QComboBox()
        self.format_combo.setFont(text_font())
        self.format_combo.addItems([FORMAT_TEXT, FORMAT_MD, FORMAT_HTML])

        self.yield_spin = QDoubleSpinBox()
        self.yield_spin.setFont(number_font())
        self.yield_spin.setDecimals(3)
        self.yield_spin.setRange(0.0, 10_000_000.0)
        self.yield_spin.setValue(recipe.yield_qty)

        self.portions_spin = QSpinBox()
        self.portions_spin.setFont(number_font())
        self.portions_spin.setRange(1, 10_000_000)
        self.portions_spin.setValue(recipe.portions)

        self.only_products_check = QCheckBox("Только продукты")
        self.only_products_check.setFont(text_font())

        form = QFormLayout()
        form.addRow("Формат:", self.format_combo)
        form.addRow("Нужный выход:", self.yield_spin)
        form.addRow("Нужно порций:", self.portions_spin)
        form.addRow(self.only_products_check)

        buttons = QDialogButtonBox()
        export_btn = buttons.addButton(
            "Экспорт", QDialogButtonBox.ButtonRole.AcceptRole
        )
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
        desired_portions = self.portions_spin.value()
        decimals = get_portions_decimals()
        only_products = self.only_products_check.isChecked()

        if fmt == FORMAT_TEXT:
            render_recipe = render_recipe_txt
            ext = "txt"
            file_filter = "Текстовые файлы (*.txt)"
        elif fmt == FORMAT_MD:
            render_recipe = render_recipe_md
            ext = "md"
            file_filter = "MD файлы (*.html)"
        else:
            render_recipe = render_recipe_html
            ext = "html"
            file_filter = "HTML файлы (*.html)"

        content = render_recipe(
            self.recipe,
            desired_portions,
            desired_yield,
            get_portions_decimals(),
            get_yield_decimals(),
            only_products,
        )
        default_name = f"{self.recipe.name}.{ext}"
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить экспорт", default_name, file_filter
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{exc}")
            return

        QMessageBox.information(
            self, "Экспорт завершён", f"Рецепт сохранён в файл:\n{path}"
        )
        self.accept()
