"""Слой доступа к SQLite базе данных рецептов."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .models import BodyItem, ProductItem, Recipe, RecipeSummary, StepItem

SCHEMA = """
CREATE TABLE IF NOT EXISTS images (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    data BLOB NOT NULL
);

CREATE TABLE IF NOT EXISTS recipes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL,
    intro        TEXT NOT NULL DEFAULT '',
    photo_id     INTEGER REFERENCES images(id) ON DELETE SET NULL,
    portions     INTEGER NOT NULL DEFAULT 1, -- how many portions the recipe is for
    yield_qty    REAL NOT NULL DEFAULT 0,    -- yield of 1 portion
    yield_unit   TEXT NOT NULL DEFAULT '',   -- gr, ml, pieces...
    closing_text TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS recipe_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id       INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    position        INTEGER NOT NULL,
    item_type       TEXT NOT NULL CHECK (item_type IN ('product', 'step')),
    product_name    TEXT,
    product_qty     REAL,
    product_unit    TEXT,
    product_comment TEXT,
    step_text       TEXT,
    step_photo_id   INTEGER REFERENCES images(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS tags (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE
);

CREATE TABLE IF NOT EXISTS recipe_tags (
    recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    tag_id    INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (recipe_id, tag_id)
);

CREATE INDEX IF NOT EXISTS idx_recipe_items_recipe ON recipe_items(recipe_id);
CREATE INDEX IF NOT EXISTS idx_recipe_tags_recipe ON recipe_tags(recipe_id);
CREATE INDEX IF NOT EXISTS idx_recipe_tags_tag ON recipe_tags(tag_id);

-- Рецепты теста: соотношения ингредиентов (пекарские проценты) для dough.py.
-- Одна строка на рецепт; доля муки в закваске и её влажность хранятся здесь же,
-- поэтому отдельная таблица starter не нужна. NULL в числовом поле означает
-- "ингредиент/параметр не используется в рецепте".
CREATE TABLE IF NOT EXISTS dough (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT    NOT NULL UNIQUE,
    yield_qty         REAL,                          -- выход теста, гр
    hydration         REAL    NOT NULL,              -- пекарская влажность теста
    egg               REAL,
    salt              REAL,
    sugar             REAL,
    oil               REAL,
    starter_name      TEXT,                          -- жидкая / Levita madre / ...
    starter_flour_part REAL,                         -- доля муки закваски в общей муке
    starter_hydration  REAL,                         -- пекарская влажность закваски
    premium_flour     REAL,                          -- доли видов муки (произвольные части)
    first_grade_flour REAL,
    whole_grain_flour REAL,
    starch            REAL,
    gluten            REAL,
    yeast             REAL,
    ascorbic_acid     REAL,
    acetic_acid       REAL
);
"""


class Database:
    def __init__(self, path: str):
        self.path = Path(path)
        is_new = not self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self._is_new = is_new

    def close(self) -> None:
        self.conn.close()

    # ------------------------------------------------------------------
    # Список рецептов
    # ------------------------------------------------------------------
    def list_recipe_summaries(self) -> list[RecipeSummary]:
        cur = self.conn.execute(
            "SELECT id, name FROM recipes ORDER BY name COLLATE NOCASE"
        )
        rows = cur.fetchall()
        result = []
        for row in rows:
            tags = self._get_recipe_tag_names(row["id"])
            result.append(RecipeSummary(id=row["id"], name=row["name"], tags=tags))
        return result

    def _get_recipe_tag_names(self, recipe_id: int) -> list[str]:
        cur = self.conn.execute(
            """
            SELECT t.name AS name
            FROM tags t
            JOIN recipe_tags rt ON rt.tag_id = t.id
            WHERE rt.recipe_id = ?
            ORDER BY t.name COLLATE NOCASE
            """,
            (recipe_id,),
        )
        return [r["name"] for r in cur.fetchall()]

    def find_recipe_id_by_name(self, name: str) -> int | None:
        """Ищет рецепт с точным совпадением названия (регистронезависимо).

        Используется импортом из Excel, чтобы не плодить дубликаты при
        повторном запуске.
        """
        row = self.conn.execute(
            "SELECT id FROM recipes WHERE name = ? COLLATE NOCASE", (name,)
        ).fetchone()
        return row["id"] if row else None

    # ------------------------------------------------------------------
    # Загрузка одного рецепта
    # ------------------------------------------------------------------
    def get_recipe(self, recipe_id: int) -> Recipe:
        row = self.conn.execute(
            "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Recipe {recipe_id} not found")

        recipe = Recipe(
            id=row["id"],
            name=row["name"],
            intro=row["intro"] or "",
            photo_id=row["photo_id"],
            portions=row["portions"],
            yield_qty=row["yield_qty"] or 0.0,
            yield_unit=row["yield_unit"] or "",
            closing_text=row["closing_text"] or "",
            tags=self._get_recipe_tag_names(recipe_id),
        )

        item_rows = self.conn.execute(
            "SELECT * FROM recipe_items WHERE recipe_id = ? ORDER BY position ",
            (recipe_id,),
        ).fetchall()
        for ir in item_rows:
            if ir["item_type"] == "product":
                product = ProductItem(
                    name=ir["product_name"] or "",
                    quantity=ir["product_qty"] or 0.0,
                    unit=ir["product_unit"] or "",
                    comment=ir["product_comment"] or "",
                    row_id=ir["id"],
                )
                recipe.body.append(BodyItem.of_product(product))
            else:
                step = StepItem(
                    text=ir["step_text"] or "",
                    photo_id=ir["step_photo_id"],
                    row_id=ir["id"],
                )
                recipe.body.append(BodyItem.of_step(step))
        return recipe

    def get_image(self, image_id: int) -> bytes | None:
        row = self.conn.execute(
            "SELECT data FROM images WHERE id = ?", (image_id,)
        ).fetchone()
        return bytes(row["data"]) if row else None

    # ------------------------------------------------------------------
    # Сохранение (вставка изображения выполняется только если байты заданы;
    # существующий photo_id используется как есть, если фото не менялось)
    # ------------------------------------------------------------------
    def _store_image_if_needed(
        self, photo_bytes: bytes | None, photo_id: int | None
    ) -> int | None:
        if photo_bytes:
            cur = self.conn.execute(
                "INSERT INTO images (data) VALUES (?)", (sqlite3.Binary(photo_bytes),)
            )
            return cur.lastrowid
        return photo_id

    def _get_or_create_tag(self, name: str) -> int | None:
        name = name.strip()
        cur = self.conn.execute(
            "SELECT id FROM tags WHERE name = ? COLLATE NOCASE", (name,)
        )
        row = cur.fetchone()
        if row:
            return row["id"]
        cur = self.conn.execute("INSERT INTO tags (name) VALUES (?)", (name,))
        return cur.lastrowid

    def save_recipe(self, recipe: Recipe) -> int | None:
        """Вставляет новый рецепт или полностью обновляет существующий.

        Возвращает id сохранённого рецепта. Старые строки recipe_items и
        привязки тегов пересоздаются заново; ссылки на изображения, которые
        перестают использоваться, превращаются в "сирот" и удаляются позже
        функцией cleanup_orphan_images().
        """
        photo_id = self._store_image_if_needed(recipe.photo_bytes, recipe.photo_id)

        if recipe.id is None:
            cur = self.conn.execute(
                """
                INSERT INTO recipes (name, intro, photo_id, portions, yield_qty, yield_unit, closing_text)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    recipe.name,
                    recipe.intro,
                    photo_id,
                    recipe.portions,
                    recipe.yield_qty,
                    recipe.yield_unit,
                    recipe.closing_text,
                ),
            )
            recipe_id = cur.lastrowid
        else:
            recipe_id = recipe.id
            self.conn.execute(
                """
                UPDATE recipes
                SET name = ?, intro = ?, photo_id = ?, portions = ?, yield_qty = ?, yield_unit = ?, closing_text = ?
                WHERE id = ?
                """,
                (
                    recipe.name,
                    recipe.intro,
                    photo_id,
                    recipe.portions,
                    recipe.yield_qty,
                    recipe.yield_unit,
                    recipe.closing_text,
                    recipe_id,
                ),
            )
            # Старые элементы тела полностью удаляем и создаём заново —
            # так проще всего корректно обработать любое изменение порядка.
            self.conn.execute(
                "DELETE FROM recipe_items WHERE recipe_id = ?", (recipe_id,)
            )
            self.conn.execute(
                "DELETE FROM recipe_tags WHERE recipe_id = ?", (recipe_id,)
            )

        for position, bi in enumerate(recipe.body):
            if bi.kind == "product" and bi.product:
                p = bi.product
                self.conn.execute(
                    """
                    INSERT INTO recipe_items
                        (recipe_id, position, item_type, product_name, product_qty, product_unit, product_comment)
                    VALUES (?, ?, 'product', ?, ?, ?, ?)
                    """,
                    (recipe_id, position, p.name, p.quantity, p.unit, p.comment),
                )
            elif bi.kind == "step" and bi.step:
                s = bi.step
                step_photo_id = self._store_image_if_needed(s.photo_bytes, s.photo_id)
                self.conn.execute(
                    """
                    INSERT INTO recipe_items (recipe_id, position, item_type, step_text, step_photo_id)
                    VALUES (?, ?, 'step', ?, ?)
                    """,
                    (recipe_id, position, s.text, step_photo_id),
                )

        for tag_name in recipe.tags:
            if not tag_name.strip():
                continue
            tag_id = self._get_or_create_tag(tag_name)
            self.conn.execute(
                "INSERT OR IGNORE INTO recipe_tags (recipe_id, tag_id) VALUES (?, ?)",
                (recipe_id, tag_id),
            )

        self.conn.commit()
        return recipe_id

    def delete_recipe(self, recipe_id: int) -> None:
        self.conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
        self.conn.commit()

    # ------------------------------------------------------------------
    # Рецепты теста (таблица dough) — используются модулем dough.py
    # ------------------------------------------------------------------
    def list_dough_recipes(self) -> list[sqlite3.Row]:
        """Все рецепты теста, в стабильном порядке по id."""
        return self.conn.execute(
            "SELECT * FROM dough ORDER BY id"
        ).fetchall()

    def get_dough_recipe(self, dough_id: int) -> sqlite3.Row:
        row = self.conn.execute(
            "SELECT * FROM dough WHERE id = ?", (dough_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Dough recipe {dough_id} not found")
        return row

    def save_dough_recipe(self, data: dict) -> int:
        """Вставляет или обновляет строку таблицы dough.

        Ожидает словарь с ключами 'name', 'yield_qty', 'hydration' и опционально
        остальными полями схемы; 'id' — если задан, выполняется UPDATE.
        Возвращает id сохранённой записи.
        """
        columns = (
            "name",
            "yield_qty",
            "hydration",
            "egg",
            "salt",
            "sugar",
            "oil",
            "starter_name",
            "starter_flour_part",
            "starter_hydration",
            "premium_flour",
            "first_grade_flour",
            "whole_grain_flour",
            "starch",
            "gluten",
            "yeast",
            "ascorbic_acid",
            "acetic_acid",
        )
        values = [data.get(col) for col in columns]
        dough_id = data.get("id")
        if dough_id is None:
            cur = self.conn.execute(
                f"INSERT INTO dough ({', '.join(columns)}) "
                f"VALUES ({', '.join('?' * len(columns))})",
                values,
            )
            dough_id = cur.lastrowid
        else:
            self.conn.execute(
                f"UPDATE dough SET {', '.join(c + ' = ?' for c in columns)} "
                "WHERE id = ?",
                (*values, dough_id),
            )
        self.conn.commit()
        return dough_id

    # ------------------------------------------------------------------
    # Обслуживание изображений
    # ------------------------------------------------------------------
    def cleanup_orphan_images(self) -> int:
        """Удаляет изображения, на которые не ссылается ни один рецепт/шаг.

        Возвращает количество удалённых изображений.
        """
        cur = self.conn.execute(
            """
            DELETE FROM images
            WHERE id NOT IN (SELECT photo_id FROM recipes WHERE photo_id IS NOT NULL)
              AND id NOT IN (SELECT step_photo_id FROM recipe_items WHERE step_photo_id IS NOT NULL)
            """
        )
        self.conn.commit()
        return cur.rowcount if cur.rowcount is not None else 0
