"""Генерация markdown-документа рецепта по шаблону Jinja2."""
# todo Наверное надо переименовать файл во что-то вроде "markdown_gen"
# todo Учесть количество порций

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .models import Recipe
from .utils import format_quantity, plural_ru

TEMPLATES_DIR = Path(__file__).parent / "templates"
TEMPLATE_NAME = "recipe.md.j2"

# Символы, имеющие специальное значение в markdown. Тексты рецепта в БД —
# обычный текст, поэтому они экранируются, чтобы отображаться буквально.
_MD_SPECIAL = re.compile(r"([\\`*_\[\]<>#|$])")


def md_escape(value: Any) -> str:
    return _MD_SPECIAL.sub(r"\\\1", str(value))


def md_cell(value: Any) -> str:
    """Экранирование для ячейки таблицы: без переводов строк."""
    return md_escape(" ".join(str(value).split()))


def one_line(value: Any) -> str:
    return " ".join(str(value).split())


def _make_environment() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=False,  # вывод — markdown, не HTML
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        undefined=StrictUndefined,
    )
    env.filters["md_escape"] = md_escape
    env.filters["md_cell"] = md_cell
    env.filters["one_line"] = one_line
    return env


_ENV = _make_environment()


def original_yield_total(recipe: Recipe) -> float:
    """Сумма количеств продуктов — начальное значение поля «нужный выход»."""
    return recipe.sum_product_quantity()


def build_context(
    recipe: Recipe,
    desired_portions: int,
    desired_yield: float,
    qty_decimals: int,
    yield_decimals: int,
) -> dict[str, Any]:
    factor = (desired_portions * desired_yield) / (recipe.portions * recipe.yield_qty)

    blocks: list[dict[str, Any]] = []
    step_no = 0
    for bi in recipe.body:
        if bi.kind == "product" and bi.product:
            p = bi.product
            row = {
                "name": p.name,
                "qty": format_quantity(p.quantity * factor, qty_decimals),
                "unit": p.unit,
                "comment": p.comment,
            }
            # Подряд идущие продукты образуют одну таблицу.
            if blocks and blocks[-1]["kind"] == "products":
                blocks[-1]["rows"].append(row)
            else:
                blocks.append({"kind": "products", "rows": [row]})
        elif bi.kind == "step" and bi.step:
            step_no += 1
            blocks.append({"kind": "step", "number": step_no, "text": bi.step.text})

    return {
        "name": recipe.name,
        "intro": recipe.intro,
        # Выход рецепта масштабируется тем же коэффициентом, что и продукты.
        "portions": desired_portions,
        "portions_label": plural_ru(desired_portions, ("порция", "порции", "порций")),
        "yield_qty": (
            format_quantity(desired_yield, yield_decimals) if recipe.yield_qty else ""
        ),
        "yield_unit": recipe.yield_unit,
        "blocks": blocks,
        "closing": recipe.closing_text,
        "tags": recipe.tags,
    }


def render_recipe_markdown(
    recipe: Recipe,
    desired_portions: int,
    desired_yield: float,
    qty_decimals: int,
    yield_decimals: int,
) -> str:
    template = _ENV.get_template(TEMPLATE_NAME)
    return template.render(
        build_context(
            recipe, desired_portions, desired_yield, qty_decimals, yield_decimals
        )
    )
