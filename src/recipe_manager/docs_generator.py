"""Генерация документа рецепта по шаблону Jinja2."""

from __future__ import annotations

import re
from itertools import groupby
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .models import Recipe
from .utils import format_quantity, plural_ru, wrap_lines

TEMPLATES_DIR = Path(__file__).parent / "templates"
TEMPLATE_TXT_NAME = "recipe.txt.j2"
TEMPLATE_MD_NAME = "recipe.md.j2"
TEMPLATE_HTML_NAME = "recipe.html.j2"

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
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=False,
        undefined=StrictUndefined,
    )
    env.filters["md_escape"] = md_escape
    env.filters["md_cell"] = md_cell
    env.filters["one_line"] = one_line
    return env


_ENV = _make_environment()


def build_context(
    recipe: Recipe,
    desired_portions: int,
    desired_yield: float,
    portions_decimals: int,
    yield_decimals: int,
    no_steps: bool,
) -> dict[str, Any]:
    factor = (desired_portions * desired_yield) / (recipe.portions * recipe.yield_qty)

    blocks: list[dict[str, Any]] = []
    step_no = 0
    for bi in recipe.body:
        if bi.kind == "product" and bi.product:
            p = bi.product
            row = {
                "name": p.name,
                "qty": format_quantity(p.quantity * factor, yield_decimals),
                "unit": p.unit,
                "comment": p.comment,
            }
            # Подряд идущие продукты образуют одну таблицу.
            if blocks and blocks[-1]["kind"] == "products":
                blocks[-1]["rows"].append(row)
            else:
                blocks.append({"kind": "products", "rows": [row]})
        elif bi.kind == "step" and bi.step and not no_steps:
            step_no += 1
            # blocks.append({"kind": "step", "number": step_no, "text": bi.step.text})
            blocks.append({"kind": "step", "text": bi.step.text})

    return {
        "name": recipe.name,
        "name_underline": "=" * len(recipe.name),
        "intro": recipe.intro,
        # Выход рецепта масштабируется тем же коэффициентом, что и продукты.
        "portions": format_quantity(desired_portions, portions_decimals),
        "portions_label": plural_ru(desired_portions, ("порция", "порции", "порций")),
        "yield_qty": (
            format_quantity(desired_yield, yield_decimals) if recipe.yield_qty else ""
        ),
        "yield_unit": recipe.yield_unit,
        "blocks": blocks,
        "closing": recipe.closing_text,
        "tags": recipe.tags,
        "product_col_width": max(
            len(b.product.name)  # ty: ignore[unresolved-attribute]
            for b in recipe.body
            if b.kind == "product"
        ),
    }


def render_recipe_md(
    recipe: Recipe,
    desired_portions: int,
    desired_yield: float,
    portions_decimals: int,
    yield_decimals: int,
    no_steps: bool,
) -> str:
    template = _ENV.get_template(TEMPLATE_MD_NAME)
    return template.render(
        build_context(
            recipe,
            desired_portions,
            desired_yield,
            portions_decimals,
            yield_decimals,
            no_steps,
        )
    )


def _reformat_steps(context: dict[str, Any]):
    result = []
    for is_step, group in groupby(context["blocks"], key=lambda x: x["kind"] == "step"):
        if is_step:
            wrapped = wrap_lines([step["text"] for step in group], 40)
            result.extend([{"kind": "step", "text": l} for l in wrapped])
        else:
            result.extend(group)
    context["blocks"] = result


def render_recipe_txt(
    recipe: Recipe,
    desired_portions: int,
    desired_yield: float,
    portions_decimals: int,
    yield_decimals: int,
    no_steps: bool,
) -> str:
    template = _ENV.get_template(TEMPLATE_TXT_NAME)
    context = build_context(
        recipe,
        desired_portions,
        desired_yield,
        portions_decimals,
        yield_decimals,
        no_steps,
    )
    _reformat_steps(context)

    return template.render(context)


def render_recipe_html(
    recipe: Recipe,
    desired_portions: int,
    desired_yield: float,
    portions_decimals: int,
    yield_decimals: int,
    no_steps: bool,
) -> str:
    template = _ENV.get_template(TEMPLATE_HTML_NAME)
    context = build_context(
        recipe,
        desired_portions,
        desired_yield,
        portions_decimals,
        yield_decimals,
        no_steps,
    )
    _reformat_steps(context)

    return template.render(context)
