"""Редактор тела рецепта: таблица вперемешку идущих продуктов и шагов.

Колонки: Название | Количество | Ед. изм. | Комментарий.
Для строки-продукта заполнены все 4 колонки (количество — жирным
моноширинным шрифтом, выровнено по правому краю, что при фиксированном
числе знаков после запятой визуально выравнивает десятичную точку;
единица измерения — жирным).
Для строки-шага единственная объединённая ячейка (колонки 1-3) курсивом
показывает текст шага, начинаясь правее колонки названий продуктов.
"""

from __future__ import annotations

from PyQt6.QtCore import QModelIndex, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..models import BodyItem, ProductItem, StepItem
from ..settings import get_portions_decimals
from ..styles import number_font, text_font
from ..utils import format_quantity
from .item_dialogs import ProductDialog, StepDialog

COL_NAME, COL_QTY, COL_UNIT, COL_COMMENT = range(4)
PHOTO_MARKER_ROLE = Qt.ItemDataRole.UserRole + 1


class BodyEditor(QWidget):
    def __init__(self, image_loader=None, parent: QWidget | None = None):
        super().__init__(parent)
        self._items: list[BodyItem] = []
        self._image_loader = image_loader
        self._row_delegates = []

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Название", "Кол-во", "Ед. изм.", "Комментарий / текст шага"]
        )
        self.table.setFont(text_font())
        self.table.horizontalHeader().setFont(text_font(bold=True))  # ty: ignore[unresolved-attribute]
        self.table.verticalHeader().setVisible(False)  # ty: ignore[unresolved-attribute]
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(True)
        self.table.horizontalHeader().setSectionResizeMode(  # ty: ignore[unresolved-attribute]
            COL_NAME, QHeaderView.ResizeMode.Interactive
        )
        self.table.horizontalHeader().setSectionResizeMode(  # ty: ignore[unresolved-attribute]
            COL_QTY, QHeaderView.ResizeMode.Interactive
        )
        self.table.horizontalHeader().setSectionResizeMode(  # ty: ignore[unresolved-attribute]
            COL_UNIT, QHeaderView.ResizeMode.Interactive
        )
        self.table.horizontalHeader().setSectionResizeMode(  # ty: ignore[unresolved-attribute]
            COL_COMMENT, QHeaderView.ResizeMode.Stretch
        )
        self.table.setColumnWidth(COL_NAME, 220)
        self.table.setColumnWidth(COL_QTY, 90)
        self.table.setColumnWidth(COL_UNIT, 90)
        self.table.doubleClicked.connect(self._edit_selected)

        add_product_btn = QPushButton("Добавить продукт")
        add_step_btn = QPushButton("Добавить шаг")
        edit_btn = QPushButton("Изменить")
        delete_btn = QPushButton("Удалить")
        up_btn = QPushButton("Вверх")
        down_btn = QPushButton("Вниз")
        for b in (
            add_product_btn,
            add_step_btn,
            edit_btn,
            delete_btn,
            up_btn,
            down_btn,
        ):
            b.setFont(text_font())

        add_product_btn.clicked.connect(self._add_product)
        add_step_btn.clicked.connect(self._add_step)
        edit_btn.clicked.connect(self._edit_selected)
        delete_btn.clicked.connect(self._delete_selected)
        up_btn.clicked.connect(lambda: self._move_selected(-1))
        down_btn.clicked.connect(lambda: self._move_selected(1))

        btn_row = QHBoxLayout()
        for b in (
            add_product_btn,
            add_step_btn,
            edit_btn,
            delete_btn,
            up_btn,
            down_btn,
        ):
            btn_row.addWidget(b)
        btn_row.addStretch(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table)
        layout.addLayout(btn_row)

    # ------------------------------------------------------------------
    def set_image_loader(self, loader) -> None:
        self._image_loader = loader

    def set_items(self, items: list[BodyItem]) -> None:
        self._items = list(items)
        self._refresh()

    def items(self) -> list[BodyItem]:
        return list(self._items)

    def _selected_row(self) -> int | None:
        rows = (
            self.table.selectionModel().selectedRows()  # ty: ignore[unresolved-attribute]
            if self.table.selectionModel()
            else []
        )
        if rows:
            return rows[0].row()
        idx = self.table.currentRow()
        return idx if idx >= 0 else None

    # ------------------------------------------------------------------
    def _add_product(self) -> None:
        dlg = ProductDialog(parent=self)
        if dlg.exec():
            product = dlg.result_product()
            if product:
                self._items.append(BodyItem.of_product(product))
                self._refresh(select_last=True)

    def _add_step(self) -> None:
        dlg = StepDialog(image_loader=self._image_loader, parent=self)
        if dlg.exec():
            step = dlg.result_step()
            if step:
                self._items.append(BodyItem.of_step(step))
                self._refresh(select_last=True)

    def _edit_selected(self) -> None:
        row = self._selected_row()
        if row is None or row >= len(self._items):
            return
        bi = self._items[row]
        if bi.kind == "product":
            dlg = ProductDialog(bi.product, parent=self)
            if dlg.exec():
                new_product = dlg.result_product()
                if new_product:
                    # Сохраняем row_id, если продукт уже существовал в БД.
                    new_product.row_id = bi.product.row_id if bi.product else None
                    self._items[row] = BodyItem.of_product(new_product)
                    self._refresh(select_row=row)
        else:
            dlg = StepDialog(bi.step, image_loader=self._image_loader, parent=self)
            if dlg.exec():
                new_step = dlg.result_step()
                if new_step:
                    new_step.row_id = bi.step.row_id if bi.step else None
                    self._items[row] = BodyItem.of_step(new_step)
                    self._refresh(select_row=row)

    def _delete_selected(self) -> None:
        row = self._selected_row()
        if row is None or row >= len(self._items):
            return
        del self._items[row]
        self._refresh(select_row=min(row, len(self._items) - 1))

    def _move_selected(self, direction: int) -> None:
        row = self._selected_row()
        if row is None:
            return
        new_row = row + direction
        if not (0 <= new_row < len(self._items)):
            return
        self._items[row], self._items[new_row] = self._items[new_row], self._items[row]
        self._refresh(select_row=new_row)

    # ------------------------------------------------------------------
    def _refresh(
        self, select_row: int | None = None, select_last: bool = False
    ) -> None:
        decimals = get_portions_decimals()
        self.table.clearSpans()
        self.table.setRowCount(len(self._items))

        for row, bi in enumerate(self._items):
            if bi.kind == "product" and bi.product:
                self._fill_product_row(row, bi.product, decimals)
            elif bi.kind == "step" and bi.step:
                self._fill_step_row(row, bi.step)
            self.table.resizeRowToContents(row)

        if select_last and self._items:
            select_row = len(self._items) - 1
        if select_row is not None and 0 <= select_row < len(self._items):
            self.table.selectRow(select_row)

    def _fill_product_row(self, row: int, product: ProductItem, decimals: int) -> None:
        name_item = QTableWidgetItem(product.name)
        name_item.setFont(text_font())
        name_item.setToolTip(product.name)
        name_item.setTextAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.table.setItem(row, COL_NAME, name_item)

        qty_item = QTableWidgetItem(format_quantity(product.quantity, decimals))
        qty_item.setFont(number_font(bold=True))
        qty_item.setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.table.setItem(row, COL_QTY, qty_item)

        unit_item = QTableWidgetItem(product.unit)
        unit_item.setFont(text_font(bold=True))
        unit_item.setTextAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.table.setItem(row, COL_UNIT, unit_item)

        comment_item = QTableWidgetItem(product.comment)
        comment_item.setFont(text_font())
        comment_item.setToolTip(product.comment)
        comment_item.setTextAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.table.setItem(row, COL_COMMENT, comment_item)

    def _fill_step_row(self, row: int, step: StepItem) -> None:
        # Пустая ячейка в колонке названий, чтобы текст шага начинался правее неё.
        # blank = QTableWidgetItem("")
        # self.table.setItem(row, COL_NAME, blank)

        marker = "📷 " if step.has_photo else ""
        step_item = QTableWidgetItem(f"{marker}{step.text}")
        f = text_font(italic=True)
        step_item.setFont(f)
        step_item.setToolTip(step.text)
        step_item.setTextAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        step_item.setForeground(QColor("#5bfce2"))
        self.table.setItem(row, COL_NAME, step_item)
        self.table.setSpan(row, COL_NAME, 1, 4)
        delegate = RecipeStepRowDelegate(parent=self.table, padding=40)
        self.table.setItemDelegateForRow(row, delegate)
        # Сохраняем ссылку на делегат в атрибуте, чтобы он не был
        # собран GC (на случай, если parent не удержит его)
        self._row_delegates.append(delegate)


class RecipeStepRowDelegate(QStyledItemDelegate):
    """
    Делегат, который добавляет левый отступ к ячейкам.
    Применяется через setItemDelegateForRow() — поэтому действует
    только на ту строку, для которой был установлен.
    """

    def __init__(self, padding: int = 20, parent=None):
        super().__init__(parent)
        self.padding = padding

    def paint(self, painter, option, index: QModelIndex):
        # Копируем опцию, чтобы не мутировать переданный объект
        opt = QStyleOptionViewItem(option)
        # Сдвигаем левую границу прямоугольника отрисовки вправо
        # adjust(left, top, right, bottom)
        opt.rect.adjust(self.padding, 0, 0, 0)
        # Рисуем стандартным способом, но уже в новом прямоугольнике
        super().paint(painter, opt, index)

    def sizeHint(self, option, index):
        # Учитываем отступ в рекомендуемом размере, чтобы текст не обрезался
        size = super().sizeHint(option, index)
        size.setWidth(size.width() + self.padding)
        return size
