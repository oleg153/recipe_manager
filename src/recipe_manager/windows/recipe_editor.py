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
    QSizePolicy,
    QSpinBox,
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
        self.resize(900, 900)

        # --- 1.1 Название ---
        self.name_edit = QLineEdit()
        self.name_edit.setFont(text_font())

        # --- 1.2 Выход ---
        self.portions = QSpinBox()
        self.portions.setRange(1, 1_000_000_000)
        self.portions.setFont(number_font())
        self.yield_qty_spin = QDoubleSpinBox()
        self.yield_qty_spin.setFont(number_font())
        self.yield_qty_spin.setDecimals(3)
        self.yield_qty_spin.setRange(0.0, 1_000_000.0)
        self.yield_unit_edit = QLineEdit()
        self.yield_unit_edit.setFont(text_font(bold=True))
        yield_row = QHBoxLayout()
        yield_row.addWidget(self.portions, 1)
        yield_row.addWidget(QLabel(" раз по "), 1)
        yield_row.addWidget(self.yield_qty_spin, 5)
        yield_row.addWidget(self.yield_unit_edit, 2)

        # --- 1.3 Вступление ---
        self.intro_edit_widget = QPlainTextEdit()
        self.intro_edit_widget.setFont(text_font())
        self.intro_edit_widget.setPlaceholderText("Необязательно")
        self.intro_edit_widget.setMaximumHeight(60)

        form = QFormLayout()
        form.addRow("Название:", self.name_edit)
        form.addRow("Выход:", yield_row)
        form.addRow("Вступление:", self.intro_edit_widget)
        # form.addRow("Фото рецепта:", self.photo_picker_widget)

        # --- Фото рецепта ---
        self.photo_picker_widget = PhotoPicker(preview_size=160)
        self.photo_picker_widget.set_loader(self.db.get_image)

        upper_row = QHBoxLayout()
        upper_row.addLayout(form, 2)
        upper_row.addWidget(self.photo_picker_widget, 1)

        # --- Тело рецепта ---
        self.body_editor = BodyEditor(image_loader=self.db.get_image)

        # --- Заключительные слова ---
        self.closing_edit = QPlainTextEdit()
        self.closing_edit.setFont(text_font())
        self.closing_edit.setPlaceholderText("Необязательно")
        self.closing_edit.setMaximumHeight(90)
        self.closing_edit.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        closing_label = QLabel("Заключительные слова:")
        closing_label.setFont(text_font(bold=True))

        closing_edit_panel = QVBoxLayout()
        closing_edit_panel.addWidget(closing_label)
        closing_edit_panel.addWidget(self.closing_edit)
        # closing_edit_panel.setAlignment(Qt.AlignmentFlag.AlignTop)

        # --- Теги ---
        self.tag_editor = TagEditor()

        tags_label = QLabel("Теги:")
        tags_label.setFont(text_font(bold=True))

        tags_panel = QVBoxLayout()
        tags_panel.addChildWidget(tags_label)
        tags_panel.addWidget(self.tag_editor)

        lower_row = QHBoxLayout()
        lower_row.addLayout(closing_edit_panel)
        lower_row.addLayout(tags_panel)

        body_label = QLabel("Продукты и шаги приготовления:")
        body_label.setFont(text_font(bold=True))

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить")  # ty: ignore[unresolved-attribute]
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")  # ty: ignore[unresolved-attribute]
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        # layout.addLayout(form)
        layout.addLayout(upper_row)
        layout.addWidget(body_label)
        layout.addWidget(self.body_editor, stretch=1)
        # layout.addWidget(closing_label)
        # layout.addWidget(self.closing_edit)
        # layout.addWidget(tags_label)
        # layout.addWidget(self.tag_editor)
        layout.addLayout(lower_row)
        layout.addWidget(buttons)

        if recipe is not None:
            self._load_recipe(recipe)

    def _load_recipe(self, recipe: Recipe) -> None:
        self.name_edit.setText(recipe.name)
        self.intro_edit_widget.setPlainText(recipe.intro)
        if recipe.photo_id is not None:
            self.photo_picker_widget.set_existing_photo(recipe.photo_id)
        self.portions.setValue(recipe.portions)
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
            intro=self.intro_edit_widget.toPlainText().strip(),
            photo_bytes=self.photo_picker_widget.result_bytes(),
            photo_id=self.photo_picker_widget.result_photo_id(),
            portions=self.portions.value(),
            yield_qty=self.yield_qty_spin.value(),
            yield_unit=self.yield_unit_edit.text().strip(),
            body=self.body_editor.items(),
            closing_text=self.closing_edit.toPlainText().strip(),
            tags=self.tag_editor.tags(),
        )
        self.db.save_recipe(recipe)
        self.accept()
