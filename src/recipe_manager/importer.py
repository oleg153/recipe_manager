"""Импорт рецептов из файлов Excel (.xlsx) в базу данных.

Формат листа Excel, который понимает импортёр:

* Строка 1 ячейка A — название рецепта.
* Строка 2 ячейка A, B — "теги:" и список тегов через запятую или пробел.
* Строка 3 ячейка A, B — "фото:" и имена файлов, разделенные запятой.
* Строка 4 ячейка A, B — "порций:" и целое.
* Строка 5 ячейка A, B, C — "выход:", число (float) и ед.изм.
* Строка 6 ячейка A, B — "вступление:" и вступление.
* Начиная со строки 6 идут вперемешку строки продуктов и строки шагов:
    - строка продукта: колонка C — название, колонка D — количество,
      колонка E — единица измерения, F - комментарий к продукту;
    - строка шага: колонка B — текст шага.
* Пустые строки пропускаются, пустых строк подряд может быть сколько угодно.

Каждый лист книги обрабатывается как отдельный рецепт (это работает как
для книг «один рецепт — один файл с одним листом», так и для книг,
где на разных листах собрано несколько рецептов). Лист без заголовка в
A1 пропускается с предупреждением.

Импорт запускается из командной строки:

    recipe-import БАЗА.db рецепты.xlsx ещё_рецепты.xlsx папка_с_рецептами/
    recipe-import БАЗА.db папка_с_рецептами/ --tags "импорт, excel"
    recipe-import БАЗА.db рецепты.xlsx --overwrite
    recipe-import БАЗА.db рецепты.xlsx --dry-run
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .db import Database
from .models import BodyItem, ProductItem, Recipe, StepItem

FIRST_BODY_ROW = 7
COL_STEP_TEXT = 2  # B
COL_PRODUCT_NAME = 3  # C
COL_QUANTITY = 4  # D
COL_UNIT = 5  # E
COL_COMMENT = 6  # D


class RecipeParseError(Exception):
    """Ошибка разбора одного листа/рецепта — не прерывает пакетный импорт."""


def _cell_str(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _cell_float(value: Any) -> float | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def _cell_int(value: Any) -> int | None:
    if isinstance(value, int):
        return int(value)
    return None


def _get_meta_cell(
    ws: Worksheet, source: str, row: int, col: int, expected_name: str
) -> Any:
    s = _cell_str(ws.cell(row=row, column=col).value)
    if not s:
        raise RecipeParseError(
            f'{source}: лист «{ws.title}» — ячейка {get_column_letter(col)}{row} должна содержать "{expected_name}", пропущен'
        )
    return ws.cell(row=row, column=col + 1).value


def parse_worksheet(ws: Worksheet, source: str, photos_dir: Path) -> Recipe:
    """Разбирает один лист Excel в объект Recipe."""
    col = 1
    row = 1
    title = _cell_str(ws.cell(row, col).value)
    if not title:
        raise RecipeParseError(
            f"{source}: лист «{ws.title}» — пустая ячейка {get_column_letter(col)}{row} (нет названия рецепта), пропущен"
        )

    row += 1
    tags_raw = _get_meta_cell(ws, source, row, col, "теги:")
    tags = _cell_str(tags_raw).replace(",", " ").split()

    row += 1
    photos_raw = _get_meta_cell(ws, source, row, 1, "фото:")
    photos = [
        photos_dir / photo.strip()
        for photo in _cell_str(photos_raw).split(";")
        if photo.strip()
    ]
    for photo in photos:
        if not photo.is_file():
            raise RecipeParseError(
                f"{source}: лист «{ws.title}» — ячейка {get_column_letter(col + 1)}{row} файл {photo} не существует, пропущен"
            )

    row += 1
    portions_raw = _get_meta_cell(ws, source, row, 1, "порций:")
    portions = _cell_int(portions_raw)
    if not portions:
        raise RecipeParseError(
            f'{source}: лист «{ws.title}» — ячейка {get_column_letter(col + 1)}{row} не содержит количества порций ("{portions_raw}"), пропущен'
        )

    row += 1
    yield_raw = _get_meta_cell(ws, source, row, col, "выход:")
    yield_qty = _cell_float(yield_raw)
    if not yield_qty:
        raise RecipeParseError(
            f'{source}: лист «{ws.title}» — ячейка {get_column_letter(col + 1)}{row} не содержит выход ("{yield_raw}"), пропущен'
        )
    yield_unit = _cell_str(ws.cell(row, col + 2).value)

    row += 1
    intro = _cell_str(_get_meta_cell(ws, source, row, col, "вступление:"))

    recipe = Recipe(
        name=title,
        intro=intro,
        tags=tags,
        portions=portions,
        yield_qty=yield_qty,
        yield_unit=yield_unit,
    )

    max_row = ws.max_row or FIRST_BODY_ROW
    for row in range(FIRST_BODY_ROW, max_row + 1):
        step_text = _cell_str(ws.cell(row=row, column=COL_STEP_TEXT).value)
        if step_text:
            recipe.body.append(BodyItem.of_step(StepItem(text=step_text)))
            continue

        name = _cell_str(ws.cell(row=row, column=COL_PRODUCT_NAME).value)
        if name:
            qty_raw = ws.cell(row=row, column=COL_QUANTITY).value
            qty = _cell_float(qty_raw)
            unit = _cell_str(ws.cell(row=row, column=COL_UNIT).value)
            comment = _cell_str(ws.cell(row=row, column=COL_COMMENT).value)
            if not unit:
                raise RecipeParseError(
                    f"{source}: лист «{ws.title}», строка {row}: "
                    f"отсутствует единица измерения продукта «{name}» "
                )
            if qty is None:
                raise RecipeParseError(
                    f"{source}: лист «{ws.title}», строка {row}: "
                    f"не удалось прочитать количество продукта «{name}» "
                    f'(значение: "{qty_raw}")'
                )
            recipe.body.append(
                BodyItem.of_product(
                    ProductItem(name=name, quantity=qty, unit=unit, comment=comment)
                )
            )
            continue

        # Полностью пустая строка — пропускаем и продолжаем читать дальше.

    if not recipe.body:
        raise RecipeParseError(
            f"{source}: лист «{ws.title}» («{title}») — не найдено ни продуктов, ни шагов, пропущен"
        )

    return recipe


def parse_workbook(path: Path, photos_dir: Path) -> list[Recipe]:
    """Возвращает список рецептов — по одному на каждый подходящий лист книги.

    Листы, которые не удалось разобрать (нет заголовка, нет ни одной строки
    тела), пропускаются с сообщением в stderr; это не останавливает импорт
    остальных листов и файлов.
    """
    wb = load_workbook(filename=str(path), read_only=True, data_only=True)
    recipes: list[Recipe] = []
    try:
        for ws in wb.worksheets:
            try:
                recipes.append(
                    parse_worksheet(ws, source=str(path), photos_dir=photos_dir)
                )
            except RecipeParseError as exc:
                print(f"  [пропущено] {exc}", file=sys.stderr)
    finally:
        wb.close()
    return recipes


def find_xlsx_files(paths: Iterable[str]) -> list[Path]:
    """Разворачивает список путей (файлы и/или папки) в список файлов .xlsx.

    Папки сканируются рекурсивно. Временные файлы Excel (~$имя.xlsx),
    которые появляются при открытой в Excel книге, пропускаются.
    """
    files: list[Path] = []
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
def parse_args(argv: list[str]) -> argparse.Namespace:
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
        "--photos",
        nargs="?",
        const=".",  # значение, если флаг указан без аргумента
        default=".",  # значение, если флаг не указан вовсе
        help="Путь к папке с фотографиями (по умолчанию текущая директория).",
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


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    extra_tags = [t.strip() for t in args.tags.split(",") if t.strip()]

    files = find_xlsx_files(args.sources)
    if not files:
        print("Не найдено ни одного файла .xlsx для импорта.", file=sys.stderr)
        return 1

    db: Database | None = None
    if not args.dry_run:
        db = Database(args.db_path)

    if not args.photos:
        print("Не указана папка с фотографиями.", file=sys.stderr)
        return 1
    photos_dir = Path(args.photos).resolve()
    if not photos_dir.is_dir():
        print(f"Папка не найдена: {photos_dir}", file=sys.stderr)
        return 1

    imported = 0
    skipped = 0
    failed = 0

    for path in files:
        print(f"Файл: {path}")
        try:
            recipes = parse_workbook(path, photos_dir)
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
            print(
                f"  • «{recipe.name}»: {n_products} продукт(ов), {n_steps} шаг(ов) — {action}"
            )

            if args.dry_run:
                imported += 1
                continue

            if existing_id is not None:
                recipe.id = existing_id
            try:
                db.save_recipe(recipe)  # ty: ignore[unresolved-attribute]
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
