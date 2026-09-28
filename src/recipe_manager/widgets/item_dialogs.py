"""Диалоги добавления/редактирования одного продукта или одного шага."""
from __future__ import annotations

from typing import Optional

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
)

from ..models import ProductItem, StepItem
from ..styles import number_font, text_font
from .photo_picker import PhotoPicker


class ProductDialog(QDialog):
    def __init__(self, product: Optional[ProductItem] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Продукт")
        self.setFont(text_font())

        self.name_edit = QLineEdit()
        self.name_edit.setFont(text_font())

        self.qty_spin = QDoubleSpinBox()
        self.qty_spin.setFont(number_font())
        self.qty_spin.setDecimals(3)
        self.qty_spin.setRange(0.0, 1_000_000.0)
        self.qty_spin.setSingleStep(1.0)

        self.unit_edit = QLineEdit()
        self.unit_edit.setFont(text_font(bold=True))

        self.comment_edit = QLineEdit()
        self.comment_edit.setFont(text_font())

        form = QFormLayout()
        form.addRow("Название продукта:", self.name_edit)
        form.addRow("Количество:", self.qty_spin)
        form.addRow("Единица измерения:", self.unit_edit)
        form.addRow("Комментарий:", self.comment_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

        if product is not None:
            self.name_edit.setText(product.name)
            self.qty_spin.setValue(product.quantity)
            self.unit_edit.setText(product.unit)
            self.comment_edit.setText(product.comment)

        self._result_product: Optional[ProductItem] = None

    def _on_accept(self) -> None:
        if not self.name_edit.text().strip():
            self.name_edit.setFocus()
            return
        self._result_product = ProductItem(
            name=self.name_edit.text().strip(),
            quantity=self.qty_spin.value(),
            unit=self.unit_edit.text().strip(),
            comment=self.comment_edit.text().strip(),
        )
        self.accept()

    def result_product(self) -> Optional[ProductItem]:
        return self._result_product


class StepDialog(QDialog):
    def __init__(self, step: Optional[StepItem] = None, image_loader=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Шаг приготовления")
        self.setFont(text_font())

        self.text_edit = QPlainTextEdit()
        self.text_edit.setFont(text_font(italic=True))
        self.text_edit.setPlaceholderText("Описание шага…")

        self.photo_picker = PhotoPicker()
        if image_loader is not None:
            self.photo_picker.set_loader(image_loader)

        form = QFormLayout()
        form.addRow("Текст шага:", self.text_edit)
        form.addRow("Фото шага:", self.photo_picker)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

        if step is not None:
            self.text_edit.setPlainText(step.text)
            if step.photo_id is not None:
                self.photo_picker.set_existing_photo(step.photo_id)

        self._result_step: Optional[StepItem] = None

    def _on_accept(self) -> None:
        text = self.text_edit.toPlainText().strip()
        if not text:
            self.text_edit.setFocus()
            return
        self._result_step = StepItem(
            text=text,
            photo_bytes=self.photo_picker.result_bytes(),
            photo_id=self.photo_picker.result_photo_id(),
        )
        self.accept()

    def result_step(self) -> Optional[StepItem]:
        return self._result_step
