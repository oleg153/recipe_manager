"""Главное окно: список рецептов, фильтр, кнопки действий."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..db import Database
from ..models import RecipeSummary
from ..settings import (
    get_filter_and_mode,
    get_filter_text,
    set_filter_and_mode,
    set_filter_text,
)
from ..styles import text_font
from ..utils import recipe_matches_filter, split_filter_words
from .export_dialog import ExportWindow
from .recipe_editor import RecipeEditorWindow
from .recipe_view import RecipeView
from .settings_dialog import SettingsWindow


class MainWindow(QMainWindow):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.setWindowTitle("Мои рецепты")
        self.resize(560, 700)

        # --- Строка фильтра ---
        self.filter_edit = QLineEdit()
        self.filter_edit.setFont(text_font())
        self.filter_edit.setPlaceholderText("Фильтр: слова через пробел…")
        self.filter_edit.textChanged.connect(self._on_filter_changed)

        self.and_mode_check = QCheckBox("Все слова (И)")
        self.and_mode_check.setFont(text_font())
        self.and_mode_check.setToolTip(
            "Отмечено — рецепт должен совпасть по всем словам фильтра (И).\n"
            "Не отмечено — достаточно совпадения хотя бы по одному слову (ИЛИ)."
        )
        self.and_mode_check.setChecked(False)
        self.and_mode_check.stateChanged.connect(self._on_filter_changed)

        clear_btn = QPushButton("Очистить")
        clear_btn.setFont(text_font())
        clear_btn.clicked.connect(self._clear_filter)

        filter_row = QHBoxLayout()
        filter_row.addWidget(self.filter_edit, stretch=1)
        filter_row.addWidget(self.and_mode_check)
        filter_row.addWidget(clear_btn)

        # --- Список рецептов ---
        self.list_widget = QListWidget()
        self.list_widget.setFont(text_font())
        self.list_widget.itemDoubleClicked.connect(self._show_selected)

        # --- Кнопки ---
        show_btn = QPushButton("Показать")
        add_btn = QPushButton("Добавить")
        edit_btn = QPushButton("Редактировать")
        delete_btn = QPushButton("Удалить")
        export_btn = QPushButton("Экспортировать")
        settings_btn = QPushButton("Настройки")
        for b in (show_btn, add_btn, edit_btn, delete_btn, export_btn, settings_btn):
            b.setFont(text_font())

        show_btn.clicked.connect(self._show_selected)
        add_btn.clicked.connect(self._add_recipe)
        edit_btn.clicked.connect(self._edit_selected)
        delete_btn.clicked.connect(self._delete_selected)
        export_btn.clicked.connect(self._export_selected)
        settings_btn.clicked.connect(self._open_settings)

        btn_row = QHBoxLayout()
        for b in (show_btn, add_btn, edit_btn, delete_btn, export_btn, settings_btn):
            btn_row.addWidget(b)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addLayout(filter_row)
        layout.addWidget(self.list_widget, stretch=1)
        layout.addLayout(btn_row)
        self.setCentralWidget(central)

        # Восстанавливаем сохранённый фильтр
        self.filter_edit.blockSignals(True)
        self.and_mode_check.blockSignals(True)
        self.filter_edit.setText(get_filter_text())
        self.and_mode_check.setChecked(get_filter_and_mode())
        self.filter_edit.blockSignals(False)
        self.and_mode_check.blockSignals(False)

        self._all_summaries: list[RecipeSummary] = []
        self.reload_recipes()

    # ------------------------------------------------------------------
    def reload_recipes(self) -> None:
        self._all_summaries = self.db.list_recipe_summaries()
        self._apply_filter()

    def _apply_filter(self) -> None:
        filter_words = split_filter_words(self.filter_edit.text())
        and_mode = self.and_mode_check.isChecked()

        self.list_widget.clear()
        for summary in self._all_summaries:
            if recipe_matches_filter(summary, filter_words, and_mode):
                item = QListWidgetItem(summary.name)
                item.setData(Qt.ItemDataRole.UserRole, summary.id)
                if summary.tags:
                    item.setToolTip("Теги: " + ", ".join(summary.tags))
                self.list_widget.addItem(item)

    def _on_filter_changed(self) -> None:
        set_filter_text(self.filter_edit.text())
        set_filter_and_mode(self.and_mode_check.isChecked())
        self._apply_filter()

    def _clear_filter(self) -> None:
        self.filter_edit.clear()

    # ------------------------------------------------------------------
    def _selected_recipe_id(self) -> int | None:
        item = self.list_widget.currentItem()
        if item is None:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _show_selected(self) -> None:
        recipe_id = self._selected_recipe_id()
        if recipe_id is None:
            QMessageBox.information(
                self, "Показ рецепта", "Сначала выберите рецепт в списке."
            )
            return
        recipe = self.db.get_recipe(recipe_id)
        dlg = RecipeView(recipe=recipe, parent=self)
        dlg.exec()

    def _add_recipe(self) -> None:
        dlg = RecipeEditorWindow(self.db, recipe=None, parent=self)
        if dlg.exec():
            self.reload_recipes()

    def _edit_selected(self) -> None:
        recipe_id = self._selected_recipe_id()
        if recipe_id is None:
            QMessageBox.information(
                self, "Редактирование", "Сначала выберите рецепт в списке."
            )
            return
        recipe = self.db.get_recipe(recipe_id)
        dlg = RecipeEditorWindow(self.db, recipe=recipe, parent=self)
        if dlg.exec():
            self.reload_recipes()

    def _delete_selected(self) -> None:
        recipe_id = self._selected_recipe_id()
        if recipe_id is None:
            QMessageBox.information(
                self, "Удаление", "Сначала выберите рецепт в списке."
            )
            return
        item = self.list_widget.currentItem()
        name = item.text() if item else ""
        ret = QMessageBox.warning(
            self,
            "Подтверждение удаления",
            f"Удалить рецепт «{name}»?\nЭто действие нельзя отменить.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ret == QMessageBox.StandardButton.Yes:
            self.db.delete_recipe(recipe_id)
            self.reload_recipes()

    def _export_selected(self) -> None:
        recipe_id = self._selected_recipe_id()
        if recipe_id is None:
            QMessageBox.information(
                self, "Экспорт", "Сначала выберите рецепт в списке."
            )
            return
        recipe = self.db.get_recipe(recipe_id)
        dlg = ExportWindow(recipe, parent=self)
        dlg.exec()

    def _open_settings(self) -> None:
        dlg = SettingsWindow(self.db, parent=self)
        dlg.exec()

    # ------------------------------------------------------------------
    def closeEvent(self, a0) -> None:
        try:
            self.db.cleanup_orphan_images()
        finally:
            super().closeEvent(a0)
