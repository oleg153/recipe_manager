"""Окно создания/редактирования рецепта."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..db import Database
from ..models import Recipe
from ..styles import number_font, text_font
from ..widgets.body_editor import BodyEditor
from ..widgets.photo_picker import PhotoPicker
from ..widgets.tag_editor import TagEditor


class RecipeEditorWindow(QDialog):
    def __init__(
        self, db: Database, recipe: Recipe | None = None, parent: QWidget | None = None
    ):
        super().__init__(parent)
        self.db = db
        self._editing_id = recipe.id if recipe else None
        self.setWindowTitle("Редактирование рецепта" if recipe else "Новый рецепт")
        self.setFont(text_font())
        self.resize(900, 1000)

        # --- Название ---
        self.name_edit = QLineEdit()
        self.name_edit.setFont(text_font())

        # --- Вступление ---
        self.intro_edit = QPlainTextEdit()
        self.intro_edit.setFont(text_font())
        self.intro_edit.setPlaceholderText("Необязательно")
        self.intro_edit.setMaximumHeight(40)

        # --- Фото рецепта ---
        self.photo_picker = PhotoPicker(preview_size=90)
        self.photo_picker.set_loader(self.db.get_image)

        # --- Выход ---
        self.yield_qty_spin = QDoubleSpinBox()
        self.yield_qty_spin.setFont(number_font())
        self.yield_qty_spin.setDecimals(3)
        self.yield_qty_spin.setRange(0.0, 1_000_000.0)
        self.yield_unit_edit = QLineEdit()
        self.yield_unit_edit.setFont(text_font(bold=True))
        yield_row = QHBoxLayout()
        yield_row.addWidget(self.yield_qty_spin)
        yield_row.addWidget(self.yield_unit_edit)

        # --- Тело рецепта ---
        self.body_editor = BodyEditor(image_loader=self.db.get_image)

        # --- Заключительные слова ---
        self.closing_edit = QPlainTextEdit()
        self.closing_edit.setFont(text_font())
        self.closing_edit.setPlaceholderText("Необязательно")
        self.closing_edit.setMaximumHeight(50)

        # --- Теги ---
        self.tag_editor = TagEditor()

        form = QFormLayout()
        form.addRow("Название:", self.name_edit)
        form.addRow("Вступление:", self.intro_edit)
        form.addRow("Фото рецепта:", self.photo_picker)
        form.addRow("Выход (количество / ед. изм.):", yield_row)

        body_label = QLabel("Продукты и шаги приготовления:")
        body_label.setFont(text_font(bold=True))

        closing_label = QLabel("Заключительные слова:")
        closing_label.setFont(text_font(bold=True))

        tags_label = QLabel("Теги:")
        tags_label.setFont(text_font(bold=True))

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить")  # ty: ignore[unresolved-attribute]
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")  # ty: ignore[unresolved-attribute]
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(body_label)
        layout.addWidget(self.body_editor, stretch=1)
        layout.addWidget(closing_label)
        layout.addWidget(self.closing_edit)
        layout.addWidget(tags_label)
        layout.addWidget(self.tag_editor)
        layout.addWidget(buttons)

        if recipe is not None:
            self._load_recipe(recipe)

    def _load_recipe(self, recipe: Recipe) -> None:
        self.name_edit.setText(recipe.name)
        self.intro_edit.setPlainText(recipe.intro)
        if recipe.photo_id is not None:
            self.photo_picker.set_existing_photo(recipe.photo_id)
        self.yield_qty_spin.setValue(recipe.yield_qty)
        self.yield_unit_edit.setText(recipe.yield_unit)
        self.body_editor.set_items(recipe.body)
        self.closing_edit.setPlainText(recipe.closing_text)
        self.tag_editor.set_tags(recipe.tags)

    def _on_save(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Проверка данных", "Укажите название рецепта.")
            self.name_edit.setFocus()
            return
        if not self.body_editor.items():
            ret = QMessageBox.question(
                self,
                "Пустой рецепт",
                "В рецепте нет ни одного продукта или шага. Сохранить всё равно?",
            )
            if ret != QMessageBox.StandardButton.Yes:
                return

        recipe = Recipe(
            id=self._editing_id,
            name=name,
            intro=self.intro_edit.toPlainText().strip(),
            photo_bytes=self.photo_picker.result_bytes(),
            photo_id=self.photo_picker.result_photo_id(),
            yield_qty=self.yield_qty_spin.value(),
            yield_unit=self.yield_unit_edit.text().strip(),
            body=self.body_editor.items(),
            closing_text=self.closing_edit.toPlainText().strip(),
            tags=self.tag_editor.tags(),
        )
        self.db.save_recipe(recipe)
        self.accept()
