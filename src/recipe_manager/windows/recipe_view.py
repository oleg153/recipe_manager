"""Окно RecipeView: просмотр рецепта в виде markdown-документа.

Документ отображается виджетом QMLabel из библиотеки QMarkdownWidget
(через подкласс RecipeMarkdownLabel), помещённым в QScrollArea.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..docs_generator import render_recipe_html, render_recipe_md, render_recipe_txt
from ..models import Recipe
from ..settings import get_portions_decimals, get_yield_decimals
from ..styles import number_font, text_font
from ..utils import plural_ru
from ..widgets.markdown_label import RecipeMarkdownLabel


class RecipeView(QDialog):
    def __init__(self, recipe: Recipe, parent: QWidget | None = None):
        super().__init__(parent)
        self.recipe = recipe
        self.setWindowTitle(f"Просмотр рецепта — {recipe.name}")
        self.setFont(text_font())
        self.resize(900, 800)

        self.label = RecipeMarkdownLabel()
        self.scroll = QScrollArea()  # ty: ignore[invalid-assignment]
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.label)

        self.portions_spin = QSpinBox()
        self.portions_spin.setRange(1, 1_000_000)
        self.portions_spin.setValue(recipe.portions)
        self.portions_spin.setFont(number_font())
        self.portions_spin.valueChanged.connect(self._render)

        self.yield_spin = QDoubleSpinBox()
        self.yield_spin.setFont(number_font())
        self.yield_spin.setDecimals(3)
        self.yield_spin.setRange(0.001, 10_000_000.0)
        self.yield_spin.setValue(recipe.yield_qty)  # total if total > 0 else 1.0)

        # Без продуктов пересчитывать нечего.
        # self.yield_spin.setEnabled(total > 0)
        self.yield_spin.valueChanged.connect(self._render)

        yield_label0 = QLabel("Выход:")
        self.yield_label_portions = QLabel(
            plural_ru(recipe.portions, ("порция", "порции", "порций")) + " по"
        )
        yield_label2 = QLabel(recipe.yield_unit)
        yield_label0.setFont(text_font())
        self.yield_label_portions.setFont(text_font())
        yield_label2.setFont(text_font())

        self.only_products_check = QCheckBox("Без шагов")
        self.only_products_check.stateChanged.connect(self._render)

        self.save_btn = QPushButton("Сохранить")
        self.save_btn.setFont(text_font())
        self.save_btn.clicked.connect(self._on_save_clicked)

        bottom = QHBoxLayout()
        bottom.addWidget(yield_label0)
        bottom.addWidget(self.portions_spin)
        bottom.addWidget(self.yield_label_portions)
        bottom.addWidget(self.yield_spin)
        bottom.addWidget(yield_label2)
        bottom.addStretch(1)
        bottom.addWidget(QLabel(f" №{recipe.id}"))
        bottom.addStretch(1)
        bottom.addWidget(self.only_products_check)
        bottom.addWidget(self.save_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(self.scroll, stretch=1)
        layout.addLayout(bottom)

        self._render()

    # ------------------------------------------------------------------
    def _render(self, *_args) -> None:
        bar = self.scroll.verticalScrollBar()  # ty: ignore[unresolved-attribute]
        position = bar.value()  # ty: ignore[unresolved-attribute]
        content = render_recipe_md(
            self.recipe,
            self.portions_spin.value(),
            self.yield_spin.value(),
            get_portions_decimals(),
            get_yield_decimals(),
            self.only_products_check.isChecked(),
        )

        self.label.setMarkdown(content)
        self.yield_label_portions.setText(
            plural_ru(self.portions_spin.value(), ("порция", "порции", "порций"))
            + " по"
        )
        # Размер метки пересчитывается после возврата в цикл событий.
        QTimer.singleShot(0, lambda: bar.setValue(position))  # ty: ignore[unresolved-attribute]

    # ------------------------------------------------------------------
    def save_to(self, path: str) -> None:
        """Записывает markdown-документ в файл (UTF-8)."""

        with open(path, "w", encoding="utf-8", newline="\n") as f:
            ext = Path(path).suffix.lower()
            if ext == ".md":
                render_recipe = render_recipe_md
            elif ext == ".html":
                render_recipe = render_recipe_html
            else:
                render_recipe = render_recipe_txt

            content = render_recipe(
                self.recipe,
                self.portions_spin.value(),
                self.yield_spin.value(),
                get_portions_decimals(),
                get_yield_decimals(),
                self.only_products_check.isChecked(),
            )

            f.write(content)

    def _on_save_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить документ",
            f"{self.recipe.name}.md",
            "Markdown (*.md);;Text (*.txt);;HTML (*.html);;Все файлы (*.*)",
        )
        if not path:
            return
        try:
            self.save_to(path)
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{exc}")
            return
        QMessageBox.information(self, "Сохранено", f"Документ сохранён в файл:\n{path}")
