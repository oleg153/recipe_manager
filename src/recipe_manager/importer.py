"""Импорт рецептов из файлов Excel (.xlsx) в базу данных.

Формат листа Excel, который понимает импортёр:

* Ячейка A1 — название рецепта.
* Начиная со строки 3 идут вперемешку строки продуктов и строки шагов:
    - строка продукта: колонка B — название, колонка C — количество,
      колонка D — единица измерения;
    - строка шага: колонка C — текст шага (колонка B пустая).
* Пустые строки пропускаются, пустых строк подряд может быть сколько угодно.

Каждый лист книги обрабатывается как отдельный рецепт (это работает как
для книг «один рецепт — один файл с одним листом», так и для книг,
где на разных листах собрано несколько рецептов). Лист без заголовка в
A1 пропускается с предупреждением.

Импорт запускается из командной строки:

    recipe-import БАЗА.db рецепты.xlsx ещё_рецепты.xlsx папка_с_рецептами/
    recipe-import БАЗА.db папка_с_рецептами/ --tags "импорт,excel"
    recipe-import БАЗА.db рецепты.xlsx --overwrite
    recipe-import БАЗА.db рецепты.xlsx --dry-run
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Iterable, List, Optional

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from .db import Database
from .models import BodyItem, ProductItem, Recipe, StepItem

FIRST_BODY_ROW = 3
COL_PRODUCT_NAME = 2  # B
COL_QTY_OR_STEP = 3  # C
COL_UNIT = 4  # D


class RecipeParseError(Exception):
    """Ошибка разбора одного листа/рецепта — не прерывает пакетный импорт."""


def _cell_str(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _cell_float(value) -> Optional[float]:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def parse_worksheet(ws: Worksheet, source: str) -> Recipe:
    """Разбирает один лист Excel в объект Recipe."""
    title = _cell_str(ws["A1"].value)
    if not title:
        raise RecipeParseError(
            f"{source}: лист «{ws.title}» — пустая ячейка A1 (нет названия рецепта), пропущен"
        )

    recipe = Recipe(name=title)

    max_row = ws.max_row or FIRST_BODY_ROW
    for row in range(FIRST_BODY_ROW, max_row + 1):
        name = _cell_str(ws.cell(row=row, column=COL_PRODUCT_NAME).value)
        qty_or_step_raw = ws.cell(row=row, column=COL_QTY_OR_STEP).value

        if name:
            qty = _cell_float(qty_or_step_raw)
            unit = _cell_str(ws.cell(row=row, column=COL_UNIT).value)
            if qty is None:
                raise RecipeParseError(
                    f"{source}: лист «{ws.title}», строка {row}: "
                    f"не удалось прочитать количество продукта «{name}» "
                    f"(значение: {qty_or_step_raw!r})"
                )
            recipe.body.append(BodyItem.of_product(ProductItem(name=name, quantity=qty, unit=unit)))
            continue

        step_text = _cell_str(qty_or_step_raw)
        if step_text:
            recipe.body.append(BodyItem.of_step(StepItem(text=step_text)))
            continue

        # Полностью пустая строка — пропускаем и продолжаем читать дальше.

    if not recipe.body:
        raise RecipeParseError(
            f"{source}: лист «{ws.title}» («{title}») — не найдено ни продуктов, ни шагов, пропущен"
        )

    return recipe


def parse_workbook(path: Path) -> List[Recipe]:
    """Возвращает список рецептов — по одному на каждый подходящий лист книги.

    Листы, которые не удалось разобрать (нет заголовка, нет ни одной строки
    тела), пропускаются с сообщением в stderr; это не останавливает импорт
    остальных листов и файлов.
    """
    wb = load_workbook(filename=str(path), read_only=True, data_only=True)
    recipes: List[Recipe] = []
    try:
        for ws in wb.worksheets:
            try:
                recipes.append(parse_worksheet(ws, source=str(path)))
            except RecipeParseError as exc:
                print(f"  [пропущено] {exc}", file=sys.stderr)
    finally:
        wb.close()
    return recipes


def find_xlsx_files(paths: Iterable[str]) -> List[Path]:
    """Разворачивает список путей (файлы и/или папки) в список файлов .xlsx.

    Папки сканируются рекурсивно. Временные файлы Excel (~$имя.xlsx),
    которые появляются при открытой в Excel книге, пропускаются.
    """
    files: List[Path] = []
    for p in paths:
        pp = Path(p)
        if pp.is_dir():
            files.extend(
                sorted(f for f in pp.rglob("*.xlsx") if not f.name.startswith("~$"))
            )
        elif pp.is_file():
            files.append(pp)
        else:
            print(f"Путь не найден: {p}", file=sys.stderr)
    return files


# ----------------------------------------------------------------------
# Командная строка
# ----------------------------------------------------------------------
def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="recipe-import",
        description="Импорт рецептов из файлов Excel (.xlsx) в базу данных Менеджера рецептов.",
    )
    parser.add_argument("db_path", help="Путь к файлу базы данных SQLite.")
    parser.add_argument(
        "sources",
        nargs="+",
        help="Один или несколько файлов .xlsx и/или папок с ними (папки сканируются рекурсивно).",
    )
    parser.add_argument(
        "--tags",
        default="",
        metavar="ТЕГ1,ТЕГ2",
        help="Теги через запятую, которые будут добавлены ко всем импортированным рецептам.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Если рецепт с таким названием уже есть в базе — заменить его содержимое "
        "(по умолчанию такой рецепт пропускается).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Только показать, что было бы импортировано, не изменяя базу данных.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    extra_tags = [t.strip() for t in args.tags.split(",") if t.strip()]

    files = find_xlsx_files(args.sources)
    if not files:
        print("Не найдено ни одного файла .xlsx для импорта.", file=sys.stderr)
        return 1

    db: Optional[Database] = None
    if not args.dry_run:
        db = Database(args.db_path)

    imported = 0
    skipped = 0
    failed = 0

    for path in files:
        print(f"Файл: {path}")
        try:
            recipes = parse_workbook(path)
        except Exception as exc:  # noqa: BLE001 - файл целиком не читается, файл пропускаем
            print(f"  [ошибка чтения файла] {exc}", file=sys.stderr)
            failed += 1
            continue

        if not recipes:
            print("  (не найдено ни одного подходящего листа с рецептом)")
            continue

        for recipe in recipes:
            recipe.tags = sorted(set(recipe.tags) | set(extra_tags))
            n_products = sum(1 for b in recipe.body if b.kind == "product")
            n_steps = sum(1 for b in recipe.body if b.kind == "step")

            existing_id = db.find_recipe_id_by_name(recipe.name) if db else None
            if existing_id is not None and not args.overwrite:
                print(
                    f"  • «{recipe.name}»: уже есть в базе — пропущен "
                    f"(используйте --overwrite для замены)"
                )
                skipped += 1
                continue

            action = "заменён" if existing_id is not None else "добавлен"
            print(f"  • «{recipe.name}»: {n_products} продукт(ов), {n_steps} шаг(ов) — {action}")

            if args.dry_run:
                imported += 1
                continue

            if existing_id is not None:
                recipe.id = existing_id
            try:
                db.save_recipe(recipe)
                imported += 1
            except Exception as exc:  # noqa: BLE001
                print(f"    [ошибка сохранения] {exc}", file=sys.stderr)
                failed += 1

    if db is not None:
        db.cleanup_orphan_images()
        db.close()

    print()
    verb = "Будет импортировано" if args.dry_run else "Импортировано"
    print(f"{verb} рецептов: {imported}")
    if skipped:
        print(f"Пропущено (уже существуют): {skipped}")
    if failed:
        print(f"Не удалось импортировать: {failed}", file=sys.stderr)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
