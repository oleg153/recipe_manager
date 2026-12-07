"""
Тесто

Модуль предназначен для расчета рецепта теста на основе соотношений ингредиентов
и выхода. Данные рецептов хранятся в таблице ``dough`` общей базы данных SQLite
(там же, где живут рецепты приложения: см. :mod:`recipe_manager.db`).

Замечание: везде, где упоминается влажность, имеется ввиду пекарская влажность,
то есть отношение воды к муке.

Идея расчета рецепта:
1. Основана на отношении общего количества воды и каждого ингредиента к количеству муки в рецепте
2. Количество закваски (которая состоит только из муки и воды) в рецепте указывается через два значения:
   - отношении количества муки в закваске к общему количеству муки в рецепте
   - пекарской влажностью закваски
   При внесении закваски количество муки и воды в рецепте правится так, чтобы общая пекарская влажность оставалась прежней
3. Общее количество муки распределено между тремя видами муки - высшего сорта, первого сорта и цельнозерновой,
   для каждой указана доля в общем количестве муки
4. Получение окончательного рецепта делается на основе нужного количества теста, расчета количеств муки, воды и закваски,
   и остальных ингредиентов

Формат таблицы БД ``dough`` (создаётся автоматически классом ``Database``):
``` sql
CREATE TABLE dough (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    name               TEXT NOT NULL UNIQUE, -- Название рецепта
    yield_qty          REAL,                 -- выход теста, гр
    hydration          REAL NOT NULL,        -- пекарская влажность теста (0.45 - пельмени, 0.7 - хлеб)
    egg                REAL,                 -- отношение массы яиц к массе муки
    salt               REAL,                 -- отношение массы соли к массе муки
    sugar              REAL,                 -- отношение массы сахара к массе муки
    oil                REAL,                 -- отношение массы жира или масла к массе муки
    starter_name       TEXT,                 -- имя закваски (жидкая / Levita madre / ...)
    starter_flour_part REAL,                 -- доля муки закваски в общей массе муки (жидкая - 0.1, LM - 0.14)
    starter_hydration  REAL,                 -- влажность закваски (жидкая - 1, LM - 0.5)
    premium_flour      REAL,                 -- доля муки высшего сорта (произвольное число)
    first_grade_flour  REAL,                 -- доля муки первого сорта (произвольное число)
    whole_grain_flour  REAL,                 -- доля цельнозерновой муки (произвольное число)
    starch             REAL,                 -- отношение массы крахмала к массе муки
    gluten             REAL,                 -- отношение массы глютена к массе муки
    yeast              REAL,                 -- отношение массы дрожжей к массе муки
    ascorbic_acid      REAL,                 -- отношение массы аскорбиновой кислоты к массе муки
    acetic_acid        REAL                  -- отношение массы уксусной кислоты к массе муки
);
```
NULL в числовом поле означает, что параметр/ингредиент в рецепте не используется.

Ранее данные хранились в отдельном yaml-файле; для разового переноса старых
рецептов предусмотрена команда ``import-yaml`` (см. ниже).
"""

import argparse
import copy
import sqlite3
import sys
from enum import StrEnum
from pathlib import Path
from typing import Any

from .db import Database


class RecipeField(StrEnum):
    """Поля верхнего уровня входных данных рецепта."""

    NAME = "name"
    YIELD_QTY = "yield_qty"
    HYDRATION = "hydration"
    STARTER = "starter"
    FLOUR = "flour"


class StarterField(StrEnum):
    """Поля (логические) закваски рецепта."""

    FLOUR_PART = "part_of_total_flour"
    HYDRATION = "hydration"
    NAME = "name"


class Ingredient(StrEnum):
    """
    Ингредиенты итогового рецепта - то, что оказывается ключами в self.recipe
    и в конечном счете попадает в выдачу get_recipe().
    """

    WATER = "water"
    EGG = "egg"
    SALT = "salt"
    SUGAR = "sugar"
    OIL = "oil"
    STARTER = "starter"
    FL_PREMIUM = "premium"
    FL_FIRST_GRADE = "first_grade"
    FL_WHOLE_GRAIN = "whole_grain"
    STARCH = "starch"
    GLUTEN = "gluten"
    YEAST = "yeast"
    ASCORBIC_ACID = "ascorbic_acid"
    ACETIC_ACID = "acetic_acid"


# Группы ингредиентов для удобства итерации
EXTRA_INGREDIENTS = (
    Ingredient.EGG,
    Ingredient.SALT,
    Ingredient.SUGAR,
    Ingredient.OIL,
    Ingredient.STARCH,
    Ingredient.GLUTEN,
    Ingredient.YEAST,
    Ingredient.ASCORBIC_ACID,
    Ingredient.ACETIC_ACID,
)
FLOUR_TYPES = (
    Ingredient.FL_PREMIUM,
    Ingredient.FL_FIRST_GRADE,
    Ingredient.FL_WHOLE_GRAIN,
)

# Соответствие: столбец таблицы dough -> логическое поле рецепта.
DOUGH_COLUMN_TO_FLOUR = {
    "premium_flour": Ingredient.FL_PREMIUM,
    "first_grade_flour": Ingredient.FL_FIRST_GRADE,
    "whole_grain_flour": Ingredient.FL_WHOLE_GRAIN,
}

# Единый источник правды: (русское название, порядок сортировки в выдаче).
_INGREDIENT_INFO: dict[Ingredient, tuple[str, int]] = {
    Ingredient.WATER: ("Вода", 1),
    Ingredient.EGG: ("Яйцо", 2),
    Ingredient.SALT: ("Соль", 3),
    Ingredient.SUGAR: ("Сахар", 4),
    Ingredient.OIL: ("Жир", 5),
    Ingredient.STARTER: (
        "Закваска",
        6,
    ),  # имя переопределяется индивидуальным именем закваски
    Ingredient.FL_PREMIUM: ("Мука в/с", 7),
    Ingredient.FL_FIRST_GRADE: ("Мука 1-го сорта", 8),
    Ingredient.FL_WHOLE_GRAIN: ("Мука цельнозерновая", 9),
    Ingredient.STARCH: ("Крахмал", 10),
    Ingredient.GLUTEN: ("Глютен", 11),
    Ingredient.ASCORBIC_ACID: ("Аскорбиновая кислота", 12),
    Ingredient.ACETIC_ACID: ("Уксусная кислота", 13),
    Ingredient.YEAST: ("Дрожжи", 14),
}

_DEFAULT_SERIAL = 99  # для сортировки неизвестных ингредиентов в конец


def _validate_top_level(params: dict) -> None:
    """Проверяет наличие обязательных полей верхнего уровня."""
    if RecipeField.NAME not in params or RecipeField.HYDRATION not in params:
        raise ValueError("Отсутствуют обязательные поля (name или hydration) в рецепте")


def row_to_params(row: sqlite3.Row) -> dict[str, Any]:
    """
    Преобразует строку таблицы dough во «вложенный» словарь параметров
    рецепта в формате, который ожидает BreadRecipe (секции starter и flour).
    NULL-столбцы отбрасываются - значит, параметр в рецепте не используется.
    """
    params: dict[str, Any] = {
        RecipeField.NAME: row["name"],
        RecipeField.HYDRATION: row["hydration"],
    }
    if row["yield_qty"] is not None:
        params[RecipeField.YIELD_QTY] = row["yield_qty"]

    for ingredient in EXTRA_INGREDIENTS:
        if row[ingredient.value] is not None:
            params[ingredient.value] = row[ingredient.value]

    if row["starter_flour_part"] is not None or row["starter_hydration"] is not None:
        starter: dict[str, Any] = {}
        if row[StarterField.NAME.value] is not None:
            starter[StarterField.NAME] = row["starter_name"]
        starter[StarterField.FLOUR_PART] = row["starter_flour_part"]
        starter[StarterField.HYDRATION] = row["starter_hydration"]
        params[RecipeField.STARTER] = starter

    flour = {
        flour_type.value: row[column]
        for column, flour_type in DOUGH_COLUMN_TO_FLOUR.items()
        if row[column] is not None
    }
    if flour:
        params[RecipeField.FLOUR] = flour

    return params


class BreadRecipe:
    """
    Класс для расчета рецепта хлеба.

    Примечание: Расчет ведется в 'пекарских процентах', где общая масса муки
    принимается за 1.0 (100%). Параметр hydration (отношение массы воды к массе муки)
    также задается как коэффициент (например, 0.65 для 65%). Финальный вес
    ингредиентов нормируется методом get_recipe в зависимости от желаемого выхода теста (amount).
    """

    def __init__(self, original_data: dict[str, Any]):
        # Используем deepcopy, чтобы не изменять вложенные словари оригинала
        params = copy.deepcopy(original_data)

        _validate_top_level(params)

        self.name: str = params.pop(RecipeField.NAME)
        self.hydration: float = self._pop_non_negative(
            params, RecipeField.HYDRATION, "влажность рецепта"
        )
        self.yield_qty: float = params.pop(RecipeField.YIELD_QTY, None)

        self.starter_name: str = ""
        self.recipe: dict[Ingredient, float] = self._build_recipe(params)
        self.total: float = sum(self.recipe.values())

    @classmethod
    def from_db_row(cls, row: sqlite3.Row) -> "BreadRecipe":
        """Создаёт рецепт из строки таблицы dough общей базы данных."""
        return cls(row_to_params(row))

    def _build_recipe(self, params: dict) -> dict[Ingredient, float]:
        """
        Собирает итоговый словарь ингредиентов рецепта: воду и закваску,
        муку по видам и дополнительные ингредиенты. Мутирует params, вынимая
        из него обработанные поля - после вызова в params должно ничего не остаться.
        """
        recipe: dict[Ingredient, float] = {Ingredient.WATER: self.hydration}
        flour_required = 1.0

        if RecipeField.STARTER in params:
            starter_flour, starter_water, flour_required = self._apply_starter(
                params.pop(RecipeField.STARTER), flour_required
            )
            recipe[Ingredient.STARTER] = starter_flour + starter_water
            recipe[Ingredient.WATER] -= starter_water

            if recipe[Ingredient.WATER] < 0:
                raise ValueError(
                    f'Влажность закваски несовместима с общей влажностью рецепта "{self.name}"'
                )

        if RecipeField.FLOUR not in params:
            raise ValueError(f'В рецепте "{self.name}" не указана мука')
        recipe.update(self._build_flour(params.pop(RecipeField.FLOUR), flour_required))

        recipe.update(self._build_extra_ingredients(params))

        if params:
            raise ValueError(
                f'В рецепте "{self.name}" обнаружены неизвестные поля: {list(params.keys())}'
            )

        return recipe

    def _apply_starter(
        self, starter: dict, flour_required: float
    ) -> tuple[float, float, float]:
        """
        Вычисляет относительное количество муки и воды в закваске, попутно
        уменьшая долю "свободной" муки (flour_required), которую еще предстоит
        распределить по видам. Устанавливает self.starter_name.
        Возвращает (мука_закваски, вода_закваски, обновленный flour_required).
        """
        flour_part = self._pop_non_negative(
            starter,
            StarterField.FLOUR_PART,
            "доля муки в закваске (starter_flour_part)",
            allow_zero=False,
        )
        hydration = self._pop_non_negative(
            starter, StarterField.HYDRATION, "влажность закваски (starter_hydration)"
        )

        name_suffix = ""
        if StarterField.NAME in starter:
            name_suffix = f" {starter.pop(StarterField.NAME)}"

        if starter:
            raise ValueError(
                f'В рецепте "{self.name}" в параметрах закваски неизвестные поля: {list(starter.keys())}'
            )

        self.starter_name = f"Закваска{name_suffix} {hydration * 100:.0f}%"

        flour_required -= flour_part
        if not 0 < flour_required <= 1.0:
            raise ValueError(
                f"Некорректная доля муки в закваске (starter_flour_part) "
                f'для рецепта "{self.name}"'
            )

        return flour_part, flour_part * hydration, flour_required

    def _build_flour(
        self, flours_dict: dict, flour_required: float
    ) -> dict[Ingredient, float]:
        """Распределяет общее количество муки по видам в соответствии с их долями."""
        total_parts = 0.0
        res: dict[Ingredient, float] = {}

        for flour_type in FLOUR_TYPES:
            if flour_type in flours_dict:
                part = self._pop_non_negative(
                    flours_dict, flour_type, f'доля муки "{flour_type}"'
                )
                res[flour_type] = part
                total_parts += part

        if total_parts == 0:
            raise ValueError(
                f'Не указано количество ни для одного вида муки для рецепта "{self.name}"'
            )
        if flours_dict:
            raise ValueError(
                f'В рецепте "{self.name}" в видах муки неизвестные поля: {list(flours_dict.keys())}'
            )

        # Нормируем доли муки так, чтобы их сумма равнялась flour_required
        for flour_type in res:
            res[flour_type] *= flour_required / total_parts

        return res

    def _build_extra_ingredients(self, params: dict) -> dict[Ingredient, float]:
        """Вынимает из params дополнительные ингредиенты (яйцо, соль и т.д.)."""
        res: dict[Ingredient, float] = {}
        for ingredient in EXTRA_INGREDIENTS:
            if ingredient in params:
                res[ingredient] = self._pop_non_negative(
                    params, ingredient, f'ингредиент "{ingredient}"'
                )
        return res

    def _pop_non_negative(
        self, source: dict, key: str, description: str, allow_zero: bool = True
    ) -> float:
        """
        Достает из словаря числовое значение по ключу и проверяет, что оно
        является неотрицательным числом (или строго положительным, если
        allow_zero=False). Общая точка валидации для всех числовых полей рецепта.
        """
        value = source.pop(key)
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise TypeError(
                f'В рецепте "{self.name}" некорректное значение поля {description}: {value!r}'
            )
        if allow_zero and value < 0:
            raise ValueError(
                f'В рецепте "{self.name}" отрицательное значение поля {description}'
            )
        if not allow_zero and value <= 0:
            raise ValueError(
                f'В рецепте "{self.name}" значение поля {description} должно быть положительным'
            )
        return value

    def get_recipe(self, amount: float | None = None) -> list[tuple[str, float]]:
        """
        Формирует итоговый список ингредиентов для заданного веса теста.
        :param amount: Желаемый итоговый вес теста. Если не задан, берется self.yield_qty.
        :return: Список кортежей (Название ингредиента, Вес).
        """
        if amount is None:
            amount = self.yield_qty
        if not amount or amount <= 0:
            raise ValueError(
                f'Для рецепта "{self.name}" не указан выход (yield_qty), '
                "задайте его в базе данных или передайте весом явно"
            )

        coefficient = amount / self.total

        # Сортируем ингредиенты по заранее заданному порядку (неизвестные - в конец)
        sorted_items = sorted(
            self.recipe.items(),
            key=lambda item: _INGREDIENT_INFO.get(item[0], ("", _DEFAULT_SERIAL))[1],
        )

        result = []
        for ingredient, weight in sorted_items:
            # Если это закваска, берем ее кастомное имя, иначе - перевод по умолчанию
            if ingredient == Ingredient.STARTER:
                display_name = self.starter_name
            else:
                display_name = _INGREDIENT_INFO[ingredient][0]
            result.append((display_name, weight * coefficient))

        return result


def get_recipe_lines(args) -> list[str]:
    rows: list[sqlite3.Row] = args.dough_rows
    if args.id > len(rows):
        raise ValueError(
            f"Неверный номер рецепта {args.id}: в базе {len(rows)} рецепт(ов)"
        )
    row = rows[args.id - 1]
    recipe = BreadRecipe.from_db_row(row)
    header = f"{args.id:2}. {recipe.name}"
    lines: list[str] = [header, "=" * len(header)]

    recipe_yield: float | None = args.recipe_yield
    if not recipe_yield:
        recipe_yield = row["yield_qty"]
    if not recipe_yield or recipe_yield <= 0:
        raise ValueError(f"Не указан или указан неверный выход рецепта: {recipe_yield}")

    products = recipe.get_recipe(recipe_yield)
    p_width = max(len(p[0]) for p in products)
    tot = 0
    for p in products:
        tot += p[1]
        lines.append(f"{p[0]:<{p_width}}  {p[1]:8.{args.precision}f}")
    lines.append("-" * (p_width + 8 + 2))
    lines.append(f"{' ':<{p_width}}  {tot:8.{args.precision}f}")
    return lines


def cmd_list(args):
    """Выводит список заголовков всех рецептов теста с номерами."""
    for row in args.dough_rows:
        print(f"{row['id']:3}. {row['name']}")


def cmd_type_recipe(args):
    """Выводит рецепт по номеру (id записи в таблице dough)."""
    n = len(args.dough_rows)
    if args.id < 1 or args.id > n:
        raise ValueError(f"Неверный номер рецепта {args.id}: должен быть от 1 до {n}")

    for l in get_recipe_lines(args):
        print(l)
    print()


def cmd_import_yaml(args):
    """Разовый перенос рецептов из старого yaml-файла в таблицу dough."""
    import yaml

    with open(args.yaml_file, "r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    if not isinstance(data, dict) or data.get("magic_word") != "recipes_yaml":
        raise ValueError("файл рецептов содержит нераспознаваемые данные")

    db: Database = args.db
    imported = skipped = 0
    for entry in data.get("recipes", []):
        flat = _yaml_entry_to_row(entry)
        existing = db.conn.execute(
            "SELECT id FROM dough WHERE name = ? COLLATE NOCASE", (flat["name"],)
        ).fetchone()
        if existing:
            skipped += 1
            continue
        del flat["id"]
        db.save_dough_recipe(flat)
        imported += 1
    print(f"Перенесено из yaml: {imported}, пропущено (уже есть): {skipped}")


def _yaml_entry_to_row(entry: dict) -> dict:
    """Конвертит запись старого yaml-формата в плоский словарь - строку таблицы dough."""
    row: dict[str, Any] = {"id": None, "name": entry["name"]}
    # в старом файле выход мог называться portion или yield_qty
    yield_qty = entry.get("yield_qty", entry.get("portion"))
    if yield_qty is not None:
        row["yield_qty"] = yield_qty
    for field in ("hydration", "egg", "salt", "sugar", "oil", "starch", "gluten",
                  "yeast", "ascorbic_acid", "acetic_acid"):
        if entry.get(field) is not None:
            row[field] = entry[field]
    starter = entry.get("starter") or {}
    if StarterField.NAME in starter:
        row["starter_name"] = starter[StarterField.NAME]
    if StarterField.FLOUR_PART in starter:
        row["starter_flour_part"] = starter[StarterField.FLOUR_PART]
    if StarterField.HYDRATION in starter:
        row["starter_hydration"] = starter[StarterField.HYDRATION]
    for col, suffix in (("premium_flour", "premium"),
                        ("first_grade_flour", "first_grade"),
                        ("whole_grain_flour", "whole_grain")):
        value = (entry.get("flour") or {}).get(suffix)
        if value is not None:
            row[col] = value
    unknown = set(entry) - {
        "name", "yield_qty", "portion", "hydration", "starter", "flour",
        *(c for c in row),
    }
    if unknown:
        raise ValueError(f"Неизвестные поля в yaml-рецепте {entry.get('name')}: {unknown}")
    return row


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="dough",
        description="Приложение рецептов хлеба",
    )
    subparsers = parser.add_subparsers(dest="command")
    parser.add_argument(
        "--db",
        dest="db_file",
        type=str,
        default="recipes.db",
        help="файл общей базы данных SQLite (таблица dough)",
    )
    parser.add_argument(
        "--show_db",
        dest="show_db",
        action="store_true",
        help="Показать расположения файла БД рецептов",
    )

    # --- команда ls / список ---
    subparsers.add_parser(
        "ls",
        aliases=["список"],
        help="Вывести список заголовков всех рецептов",
    ).set_defaults(func=cmd_list)

    # --- команда type / выведи ---
    p_type = subparsers.add_parser(
        "cat",
        aliases=["type", "выведи"],
        help="Вывести рецепт",
    )
    p_type.add_argument(
        "id",
        type=int,
        metavar="номер",
        help="Номер (id) рецепта в таблице dough",
    )
    p_type.add_argument(
        "recipe_yield",
        type=int,
        nargs="?",
        default=None,
        metavar="выход",
        help="Выход (необязательно)",
    )
    p_type.add_argument(
        "-т",
        "-p",
        "--точность",
        "--precision",
        dest="precision",
        type=int,
        default=1,
        help="Точность вычислений",
    )
    p_type.set_defaults(func=cmd_type_recipe)

    # --- команда import-yaml / перенос из старого yaml ---
    p_imp = subparsers.add_parser(
        "import-yaml",
        aliases=["перенеси"],
        help="Перенести рецепты из старого yaml-файла в таблицу dough",
    )
    p_imp.add_argument(
        "yaml_file",
        metavar="yaml",
        help="Путь к yaml-файлу с рецептами (старый формат)",
    )
    p_imp.set_defaults(func=cmd_import_yaml)

    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        if args.show_db:
            print(f'Файл БД "{Path(args.db_file).resolve()}"\n')

        db = Database(args.db_file)
        args.db = db
        args.dough_rows = db.list_dough_recipes()

        # 0. команда отсутствует → ведём себя как `ls`
        if args.command is None:
            cmd_list(args)
            return 0

        return args.func(args) or 0
    except (ValueError, TypeError, KeyError, sqlite3.Error) as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
