"""Виджет выбора/просмотра/удаления фотографии (для рецепта и для шага)."""
from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..styles import text_font

IMAGE_FILTER = "Изображения (*.png *.jpg *.jpeg *.bmp *.gif);;Все файлы (*.*)"


class PhotoPicker(QWidget):
    """Показывает превью фото и кнопки «Обзор…» / «Удалить фото»."""

    def __init__(self, preview_size: int = 160, parent: QWidget | None = None):
        super().__init__(parent)
        self._preview_size = preview_size
        # Текущие байты фото (новые, выбранные пользователем в этой сессии
        # редактирования) — None, если фото не менялось.
        self._new_bytes: Optional[bytes] = None
        # id уже сохранённого в БД изображения (если есть и не было удалено).
        self._existing_photo_id: Optional[int] = None
        # Флаг: пользователь явно нажал «Удалить фото».
        self._removed = False

        self.preview = QLabel("Нет фото")
        self.preview.setFont(text_font())
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setFixedSize(preview_size, preview_size)
        self.preview.setStyleSheet("border: 1px solid palette(mid);")
        self.preview.setScaledContents(False)

        browse_btn = QPushButton("Обзор…")
        browse_btn.setFont(text_font())
        browse_btn.clicked.connect(self._browse)

        self.remove_btn = QPushButton("Удалить фото")
        self.remove_btn.setFont(text_font())
        self.remove_btn.clicked.connect(self._remove)

        btn_col = QVBoxLayout()
        btn_col.addWidget(browse_btn)
        btn_col.addWidget(self.remove_btn)
        btn_col.addStretch(1)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.preview)
        layout.addLayout(btn_col)
        layout.addStretch(1)

        self._update_preview()

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Выберите фотографию", "", IMAGE_FILTER)
        if not path:
            return
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            return
        self._new_bytes = data
        self._existing_photo_id = None
        self._removed = False
        self._update_preview()

    def _remove(self) -> None:
        self._new_bytes = None
        self._existing_photo_id = None
        self._removed = True
        self._update_preview()

    def _current_pixmap_bytes(self) -> Optional[bytes]:
        return self._new_bytes

    def _update_preview(self) -> None:
        data = self._new_bytes
        if data is not None:
            pix = QPixmap()
            pix.loadFromData(data)
            if not pix.isNull():
                self.preview.setPixmap(
                    pix.scaled(
                        self._preview_size,
                        self._preview_size,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                return
        if self._existing_photo_id is not None and self._loader:
            data = self._loader(self._existing_photo_id)
            if data:
                pix = QPixmap()
                pix.loadFromData(data)
                if not pix.isNull():
                    self.preview.setPixmap(
                        pix.scaled(
                            self._preview_size,
                            self._preview_size,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )
                    return
        self.preview.setPixmap(QPixmap())
        self.preview.setText("Нет фото")

    # Загрузчик байтов существующего фото по id (устанавливается извне,
    # обычно как db.get_image), нужен чтобы не тянуть БД в этот виджет напрямую.
    _loader = None

    def set_loader(self, loader) -> None:
        self._loader = loader

    def set_existing_photo(self, photo_id: Optional[int]) -> None:
        self._existing_photo_id = photo_id
        self._new_bytes = None
        self._removed = False
        self._update_preview()

    def result_bytes(self) -> Optional[bytes]:
        """Новые байты фото, если пользователь выбрал новый файл, иначе None."""
        return self._new_bytes

    def result_photo_id(self) -> Optional[int]:
        """id существующего фото, которое нужно оставить как есть (если фото
        не менялось и не было удалено), иначе None."""
        if self._removed or self._new_bytes is not None:
            return None
        return self._existing_photo_id
