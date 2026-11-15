import os

# QMarkdownWidget работает через qtpy; явно выбираем PyQt6 до любых импортов Qt.
os.environ.setdefault("QT_API", "pyqt6")
