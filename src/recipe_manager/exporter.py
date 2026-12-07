"""Преобразование рецептов в форму текста, markdown или html"""

from __future__ import annotations

import argparse
import sys
from argparse import Namespace

from recipe_manager.docs_generator import Format, render_recipe
from recipe_manager.settings import get_portions_decimals, get_yield_decimals
from recipe_manager.utils import recipe_matches_filter

from .db import Database


def _int_in_range(lo: int, hi: int):
    """Фабрика функции-валидатора для argparse (int в диапазоне)."""

    def _validate(value: str) -> int:
        try:
            n = int(value)
        except ValueError:
            raise argparse.ArgumentTypeError(
                f"ожидалось целое число, получено {value!r}"
            )
        if not (lo <= n <= hi):
            raise argparse.ArgumentTypeError(
                f"значение должно быть в диапазоне {lo}..{hi}"
            )
        return n

    return _validate


def list_recipes(args: Namespace) -> int:
    db = Database(args.db_path)
    recipes = db.list_recipe_summaries()
    for r in recipes:
        if recipe_matches_filter(r, args.words, not args.or_mode):
            print(f"{r.id:5} {r.name}")
    return 0


def output_recipe(args: Namespace) -> int:
    db = Database(args.db_path)
    recipe = db.get_recipe(args.id)
    desired_portions = args.portions if args.portions is not None else recipe.portions
    desired_yield = args.yield_qty if args.yield_qty is not None else recipe.yield_qty
    yield_decimals = args.ydec if args.ydec is not None else get_yield_decimals()
    portions_decimals = args.pdec if args.pdec is not None else get_portions_decimals()
    print(
        render_recipe(
            recipe,
            args.format,
            desired_portions,
            desired_yield,
            portions_decimals,
            yield_decimals,
            args.no_steps,
        )
    )
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="recipe-export",
        description="Вывод рецептов в поток стандартного вывода.",
        epilog=(
            "Примеры:\n"
            '  recipe-export "c:\\storage\\t.db" ls\n'
            '  recipe-export "c:\\storage\\t.db" ls -w "abc, def" --or\n'
            '  recipe-export "c:\\storage\\t.db" cat 1001 -f txt\n'
            '  recipe-export "c:\\storage\\t.db" cat 1001 -p 1.5 -y 2 --pdec 2\n'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # 1) Обязательный позиционный аргумент — путь к БД
    parser.add_argument("db_path", help="Путь к файлу базы данных SQLite.")

    # 2) Подкоманды (второй обязательный позиционный аргумент)
    subparsers = parser.add_subparsers(
        dest="command",
        metavar="COMMAND",
        required=True,
        help="Команды: ls | cat",
    )

    # --- ls ---
    ls_parser = subparsers.add_parser(
        "ls",
        aliases=["list"],
        help="Показать рецепты.",
        description="Показать рецепты, отфильтрованные с помощью tags.",
    )
    ls_parser.add_argument(
        "-w",
        "--words",
        metavar="WORD1,WORD2,...",
        default=None,
        type=lambda s: [t.strip() for t in s.split(",") if t.strip()],
        help="список слов фильтра, разделенных запятыми, например 'суп, франция'.",
    )

    ls_parser.add_argument(
        "--or",
        dest="or_mode",
        action="store_true",
        help="Использовать логику ИЛИ при фильтрации по словам "
        "(достаточно совпадения любого слова)",
    )

    # --- cat ---
    cat_parser = subparsers.add_parser(
        "cat",
        aliases=["type", "print"],
        help="Вывести рецепт.",
        description="Вывести рецепт с указанным номером.",
    )
    cat_parser.add_argument(
        "id",
        metavar="ID",
        type=int,
        help="Номер рецепта, например 1001",
    )
    cat_parser.add_argument(
        "-f",
        "--format",
        dest="format",
        metavar="FORMAT",
        choices=["md", "txt", "html"],
        default="txt",
        help="Формат вывода: md, txt, html (default: txt).",
    )
    cat_parser.add_argument(
        "-p",
        "--portions",
        type=float,
        default=None,
        help="Значение portions (float)",
    )
    cat_parser.add_argument(
        "-y",
        "--yield",
        dest="yield_qty",  # 'yield' — зарезервированное слово
        type=float,
        default=None,
        help="Значение yield (float)",
    )
    cat_parser.add_argument(
        "--pdec",
        type=_int_in_range(0, 6),
        default=None,
        help="Кол-во знаков для portions (0..6)",
    )
    cat_parser.add_argument(
        "--ydec",
        type=_int_in_range(0, 6),
        default=None,
        help="Кол-во знаков для yield (0..6)",
    )
    cat_parser.add_argument(
        "--no-steps",
        "-n",
        dest="no_steps",
        action="store_true",
        help="Не показывать шаги приготовления, только продукты",
    )

    args = parser.parse_args(argv)
    args.command = {"list": "ls", "type": "cat", "print": "cat"}.get(
        args.command, args.command
    )
    if hasattr(args, "format"):
        args.format = Format(args.format)
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.command == "ls":
        return list_recipes(args)
    if args.command == "cat":
        return output_recipe(args)
    print(f"Неизвестная команда '{args.command}'", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
