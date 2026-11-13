from functools import cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, Template
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from QMarkdownWidget import QMView

from recipe_manager.models import ProductItem, Recipe
from recipe_manager.styles import text_font


@cache
def _get_template() -> Template:
    """Загружает шаблон рецепта один раз за время работы программы."""
    base_dir = Path(__file__).resolve().parent
    templates_dir = base_dir / "resources" / "templates"
    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=False,
    )
    return env.get_template("sample.md.jn")


class RecipeViewWindow(QDialog):
    def __init__(self, recipe: Recipe, parent: QWidget | None = None):
        super().__init__(parent)
        self.recipe = recipe
        self._markdown_text: str = ""
        self.factor = 1.0  # отношение нужного выхода к выходу рецепта
        self.setWindowTitle("Просмотр рецепта")
        self.setFont(text_font())
        self.resize(900, 900)

        # --- QMarkdownWidget ---
        self.md_view = QMView()

        # --- кнопка сохранения ---
        self.save_btn = QPushButton("Сохранить")
        self.save_btn.clicked.connect(self.save_markdown)

        # --- компоновка ---
        layout = QVBoxLayout(self)
        layout.addWidget(self.md_view)
        layout.addWidget(self.save_btn)

    def _load_markdown(self):
        def set_product_row(p: ProductItem) -> dict[str, str | float]:
            return {
                "product": p.name,
                "quantity": p.quantity,
                "unit": p.unit,
                "comment": p.comment,
            }

        template = _get_template()

        products = [set_product_row(p) for p in self.recipe.products()]  # ty: ignore[invalid-argument-type]

        # id: int | None = None
        # name: str = ""
        #
        # self.name_edit.setText(recipe.name)
        # self.intro_edit_widget.setPlainText(recipe.intro)
        # if recipe.photo_id is not None:
        #     self.photo_picker_widget.set_existing_photo(recipe.photo_id)
        # self.portions.setValue(recipe.portions)
        # self.yield_qty_spin.setValue(recipe.yield_qty)
        # self.yield_unit_edit.setText(recipe.yield_unit)
        # self.body_editor.set_items(recipe.body)
        # self.closing_edit.setPlainText(recipe.closing_text)
        # self.tag_editor.set_tags(recipe.tags)

        # --- данные для шаблона ---
        # total = self.recipe.sum_product_quantity()

        context = {
            "name": self.recipe.name,
            "intro": self.recipe.intro,
            "portions": self.recipe.portions,
            "yield_qty": self.recipe.yield_qty,
            "yield_unit": self.recipe.yield_unit,
            "closing_text": self.recipe.closing_text,
            "tags": ", ".join(self.recipe.tags),
            "products": products,
        }

        self._markdown_text = template.render(**context)
        self.md_view.setMarkdown(self._markdown_text)

    def save_markdown(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить Markdown", "", "Markdown Files (*.md);;All Files (*)"
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self._markdown_text)
        except OSError as e:
            print(f"Ошибка сохранения: {e}")


# if __name__ == "__main__":
#     app = QApplication(sys.argv)
#     window = RecipeViewWindow()
#     window.show()
#     sys.exit(app.exec())
