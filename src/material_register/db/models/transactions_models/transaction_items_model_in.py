from typing import Any

from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel

from material_register.db.config.model_constants import (
    ITEM_MODEL_IN_COLUMNS,
    ITEM_MODEL_IN_COLUMNS_MAP,
    ITEM_MODEL_IN_LIST_COLUMNS,
)
from material_register.domain.transaction_item_dataclass import TransactionItem
from material_register.utils.formatting_utils import (
    format_number_to_locale,
    round_financial_amount,
)


class TransactionItemsModelIn(QStandardItemModel):
    def __init__(self, price_suffix: str) -> None:
        super().__init__()
        self._price_suffix = price_suffix
        self._setup_model()

    def data(
        self, index: QModelIndex, role: Qt.ItemDataRole = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        if not index.isValid():
            return None
        column = index.column()
        total_column = ITEM_MODEL_IN_COLUMNS.index("totalPrice")
        if role == Qt.ItemDataRole.DisplayRole:
            if column == total_column:
                value = self.data(index, Qt.ItemDataRole.UserRole)
                if value is None:
                    return ""
                return f"{format_number_to_locale(value)} {self._price_suffix}"
            if column == ITEM_MODEL_IN_COLUMNS.index("unitCount"):
                value = self.data(index, Qt.ItemDataRole.UserRole)
                commodity_suffix = self.data(index, Qt.ItemDataRole.UserRole + 1)
                if value is None:
                    return ""
                return f"{format_number_to_locale(value)} {commodity_suffix}"
            if column == ITEM_MODEL_IN_COLUMNS.index("pricePerUnit"):
                value = self.data(index, Qt.ItemDataRole.UserRole)
                if value is None:
                    return ""
                return f"{format_number_to_locale(value)} {self._price_suffix}"
            return super().data(index, role)
        if role == Qt.ItemDataRole.TextAlignmentRole:
            if column == total_column:
                return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            return Qt.AlignmentFlag.AlignCenter
        return super().data(index, role)

    def add_item(self, transaction_item: dict[str, str | int | float]) -> None:
        items_list = []
        for key in ITEM_MODEL_IN_LIST_COLUMNS:
            value = TransactionItemsModelIn._create_item(transaction_item[key])
            if key == "category":
                value.setData(transaction_item, Qt.ItemDataRole.UserRole)
            if key == "unitCount":
                value.setData(transaction_item["unitCount"], Qt.ItemDataRole.UserRole)
                value.setData(
                    transaction_item["commoditySuffix"], Qt.ItemDataRole.UserRole + 1
                )
            if key == "pricePerUnit":
                value.setData(
                    transaction_item["pricePerUnit"], Qt.ItemDataRole.UserRole
                )
            items_list.append(value)
        total = TransactionItemsModelIn.get_item_total_count(
            transaction_item["unitCount"], transaction_item["pricePerUnit"]
        )
        items_list.append(total)
        self.appendRow(items_list)

    def update_item(self, row: int, data: dict[str, str | int | float]) -> None:
        for column, key in enumerate(ITEM_MODEL_IN_COLUMNS):
            index = self.index(row, column)
            if key == "category":
                self.setData(index, data, Qt.ItemDataRole.UserRole)
                self.setData(index, data["category"], Qt.ItemDataRole.DisplayRole)
            elif key == "unitCount":
                self.setData(index, data["unitCount"], Qt.ItemDataRole.UserRole)
                self.setData(
                    index, data["commoditySuffix"], Qt.ItemDataRole.UserRole + 1
                )
                self.setData(index, data["unitCount"], Qt.ItemDataRole.DisplayRole)
            elif key == "pricePerUnit":
                self.setData(index, data["pricePerUnit"], Qt.ItemDataRole.UserRole)
            elif key == "totalPrice":
                total = self._calculate_total_count(
                    data["unitCount"], data["pricePerUnit"]
                )
                self.setData(index, total, Qt.ItemDataRole.UserRole)
                self.setData(index, total, Qt.ItemDataRole.DisplayRole)
            else:
                self.setData(index, data[key], Qt.ItemDataRole.DisplayRole)

    def delete_item(self, index: QModelIndex) -> None:
        self.removeRow(index.row())

    def return_total(self) -> str:
        total_count = format_number_to_locale(self._calculate_total_price())
        return f"{total_count} {self._price_suffix}"

    def get_transaction_item_data(
        self, index: QModelIndex
    ) -> dict[str, str | int | float]:
        return self.item(index.row(), 0).data(Qt.ItemDataRole.UserRole)

    def get_data(self) -> list[TransactionItem]:
        transaction_items = []
        for row in range(self.rowCount()):
            item = self.item(row, 0).data(Qt.ItemDataRole.UserRole)
            transaction_items.append(
                TransactionItem(
                    commodity_id=item["commodityId"],
                    unit_count=item["unitCount"],
                    price_per_unit=item["pricePerUnit"],
                )
            )
        return transaction_items

    def _calculate_total_price(self) -> float:
        total_count = 0.0
        for row in range(self.rowCount()):
            item_data = self.item(row, 0).data(Qt.ItemDataRole.UserRole)
            total_count += round_financial_amount(
                item_data["unitCount"] * item_data["pricePerUnit"]
            )
        return total_count

    def _setup_model(self) -> None:
        self.setColumnCount(len(ITEM_MODEL_IN_COLUMNS))

    @staticmethod
    def get_item_total_count(unit: float, price_per_unit: float) -> QStandardItem:
        total = TransactionItemsModelIn._calculate_total_count(unit, price_per_unit)
        item = QStandardItem(str(total))
        item.setData(total, Qt.ItemDataRole.UserRole)
        return item

    @staticmethod
    def _calculate_total_count(unit: float, price_per_unit: float) -> float:
        return round_financial_amount(unit * price_per_unit)

    @staticmethod
    def get_columns_map() -> dict[str, int]:
        return ITEM_MODEL_IN_COLUMNS_MAP

    @staticmethod
    def _create_item(value: str) -> QStandardItem:
        item = QStandardItem(str(value))
        return item
