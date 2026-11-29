"""Формирование текстового/HTML представления рецепта для экспорта."""
# todo Учесть количество порций, и в диалоге, где вводим потребное количество, и в расчете строк
# todo перевести генерауию текста на jinja

# deprecated
# !!!Это все устарело!!!
# todo Учесть количество порций, и в диалоге, где вводим потребное количество, и в расчете строк
# todo перевести генерацию текста и html на jinja

from __future__ import annotations

from html import escape

from .models import Recipe
from .utils import format_quantity, scale_factor


def _scale_factor(recipe: Recipe, desired_yield: float) -> float:
    return scale_factor(recipe.sum_product_quantity(), desired_yield)


def render_text(
    recipe: Recipe,
    desired_yield: float,
    desired_portions: int,
    only_products: bool,
    decimals: int,
) -> str:
    scale = recipe.portions * recipe.yield_qty / desired_portions / desired_yield
    lines: list[str] = [recipe.name, "=" * len(recipe.name), ""]

    if only_products:
        for p in recipe.products():
            qty = format_quantity(p.quantity * scale, decimals)  # ty: ignore[unresolved-attribute]
            comment = f" ({p.comment})" if p.comment else ""  # ty: ignore[unresolved-attribute]
            lines.append(f"- {p.name}: {qty} {p.unit}{comment}")  # ty: ignore[unresolved-attribute]
        total = format_quantity(recipe.sum_product_quantity() * scale, decimals)
        lines.append("")
        lines.append(f"Итого: {total}")
        return "\n".join(lines)

    if recipe.intro:
        lines.append(recipe.intro)
        lines.append("")

    lines.append(
        f"Выход: {format_quantity(recipe.yield_qty, decimals)} {recipe.yield_unit}".rstrip()
    )
    lines.append("")

    product_no = 0
    for bi in recipe.body:
        if bi.kind == "product" and bi.product:
            product_no += 1
            p = bi.product
            qty = format_quantity(p.quantity * scale, decimals)
            comment = f" ({p.comment})" if p.comment else ""
            lines.append(f"{product_no:2d}. {p.name:26} {qty} {p.unit}{comment}")
        elif bi.kind == "step" and bi.step:
            lines.append(f"      {bi.step.text}")

    if recipe.closing_text:
        lines.append("")
        lines.append(recipe.closing_text)

    if recipe.tags:
        lines.append("")
        lines.append("Теги: " + ", ".join(recipe.tags))

    return "\n".join(lines)


def render_html(
    recipe: Recipe, desired_yield: float, only_products: bool, decimals: int
) -> str:
    scale = _scale_factor(recipe, desired_yield)
    parts: list[str] = [
        "<html><head><meta charset='utf-8'>",
        "<style>",
        "body{font-family:Cambria, serif; font-size:14pt;}",
        "h1{font-size:20pt;}",
        ".qty{font-family:Consolas, monospace; font-weight:bold;}",
        ".unit{font-weight:bold;}",
        ".step{font-style:italic; margin:4px 0;}",
        "table{border-collapse:collapse;}",
        "td{padding:2px 8px;}",
        "</style></head><body>",
    ]
    parts.append(f"<h1>{escape(recipe.name)}</h1>")

    if only_products:
        parts.append("<table>")
        for p in recipe.products():
            qty = format_quantity(p.quantity * scale, decimals)  # ty: ignore[unresolved-attribute]
            comment = f" <i>({escape(p.comment)})</i>" if p.comment else ""  # ty: ignore[unresolved-attribute]
            parts.append(
                f"<tr><td>{escape(p.name)}</td>"  # ty: ignore[unresolved-attribute]
                f"<td class='qty'>{escape(qty)}</td>"
                f"<td class='unit'>{escape(p.unit)}</td>"  # ty: ignore[unresolved-attribute]
                f"<td>{comment}</td></tr>"
            )
        parts.append("</table>")
        total = format_quantity(recipe.sum_product_quantity() * scale, decimals)
        parts.append(f"<p><b>Итого:</b> <span class='qty'>{escape(total)}</span></p>")
        parts.append("</body></html>")
        return "\n".join(parts)

    if recipe.intro:
        parts.append(f"<p>{escape(recipe.intro)}</p>")

    parts.append(
        f"<p><b>Выход:</b> <span class='qty'>{escape(format_quantity(recipe.yield_qty, decimals))}</span> "
        f"<span class='unit'>{escape(recipe.yield_unit)}</span></p>"
    )

    parts.append("<table>")
    step_no = 0
    for bi in recipe.body:
        if bi.kind == "product" and bi.product:
            p = bi.product
            qty = format_quantity(p.quantity * scale, decimals)
            comment = f" <i>({escape(p.comment)})</i>" if p.comment else ""
            parts.append(
                f"<tr><td>{escape(p.name)}</td>"
                f"<td class='qty'>{escape(qty)}</td>"
                f"<td class='unit'>{escape(p.unit)}</td>"
                f"<td>{comment}</td></tr>"
            )
        elif bi.kind == "step" and bi.step:
            step_no += 1
            parts.append(
                f"<tr><td></td><td colspan='3' class='step'>{step_no}. {escape(bi.step.text)}</td></tr>"
            )
    parts.append("</table>")

    if recipe.closing_text:
        parts.append(f"<p>{escape(recipe.closing_text)}</p>")

    if recipe.tags:
        parts.append(f"<p><b>Теги:</b> {escape(', '.join(recipe.tags))}</p>")

    parts.append("</body></html>")
    return "\n".join(parts)
