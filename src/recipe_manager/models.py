"""Модели данных приложения (без зависимости от Qt/SQLite)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ProductItem:
    """Один продукт в теле рецепта."""

    name: str = ""
    quantity: float = 0.0
    unit: str = ""
    comment: str = ""
    # id строки recipe_items в БД (None для новых, ещё не сохранённых)
    row_id: Optional[int] = None


@dataclass
class StepItem:
    """Один шаг приготовления в теле рецепта."""

    text: str = ""
    # Байты новой/изменённой фотографии шага (если пользователь её выбрал).
    photo_bytes: Optional[bytes] = None
    # id уже сохранённого изображения в таблице images (если фото не менялось).
    photo_id: Optional[int] = None
    row_id: Optional[int] = None

    @property
    def has_photo(self) -> bool:
        return bool(self.photo_bytes) or self.photo_id is not None


@dataclass
class BodyItem:
    """Элемент тела рецепта: либо продукт, либо шаг, в заданном порядке."""

    kind: str  # "product" или "step"
    product: Optional[ProductItem] = None
    step: Optional[StepItem] = None

    @staticmethod
    def of_product(p: ProductItem) -> "BodyItem":
        return BodyItem(kind="product", product=p)

    @staticmethod
    def of_step(s: StepItem) -> "BodyItem":
        return BodyItem(kind="step", step=s)


@dataclass
class Recipe:
    """Полный рецепт."""

    id: Optional[int] = None
    name: str = ""
    intro: str = ""
    # Байты новой/изменённой фотографии рецепта.
    photo_bytes: Optional[bytes] = None
    # id уже сохранённого изображения (если фото не менялось при редактировании).
    photo_id: Optional[int] = None
    yield_qty: float = 0.0
    yield_unit: str = ""
    body: List[BodyItem] = field(default_factory=list)
    closing_text: str = ""
    tags: List[str] = field(default_factory=list)

    @property
    def has_photo(self) -> bool:
        return bool(self.photo_bytes) or self.photo_id is not None

    def products(self) -> List[ProductItem]:
        return [bi.product for bi in self.body if bi.kind == "product" and bi.product]

    def sum_product_quantity(self) -> float:
        return sum(p.quantity for p in self.products())


@dataclass
class RecipeSummary:
    """Краткая информация о рецепте для списка на главном экране."""

    id: int
    name: str
    tags: List[str]
