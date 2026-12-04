"""Точка входа приложения.

Запуск: recipe-manager /путь/к/базе.db
(или: python -m recipe_manager.main /путь/к/базе.db)
"""
# todo доделать шаблон html (Заголовок, язык, CSS)

# todo сделать количество порций не целым, а плавающим

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PyQt6.QtCore import QCoreApplication, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QMessageBox

from .db import Database
from .styles import apply_application_font
from .windows.main_window import MainWindow

ICON_PATH = Path(__file__).parent / "resources" / "icon.png"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="recipe-manager",
        description="Приложение для управления кулинарными рецептами.",
    )
    parser.add_argument(
        "db_path",
        help="Путь к файлу базы данных SQLite (будет создан, если не существует).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)

    # Требование QtWebEngine (используется QMarkdownWidget): атрибут задаётся до QApplication.
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    apply_application_font(app)
    if ICON_PATH.exists():
        app.setWindowIcon(QIcon(str(ICON_PATH)))

    try:
        db = Database(args.db_path)
    except Exception as exc:  # noqa: BLE001 - показываем пользователю любую ошибку открытия БД
        QMessageBox.critical(None, "Ошибка", f"Не удалось открыть базу данных:\n{exc}")
        return 1

    window = MainWindow(db)
    if ICON_PATH.exists():
        window.setWindowIcon(QIcon(str(ICON_PATH)))
    window.show()

    exit_code = app.exec()
    db.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
