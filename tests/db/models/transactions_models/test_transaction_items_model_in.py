import pytest
from PySide6.QtCore import Qt

from material_register.db.config.model_constants import ITEM_MODEL_IN_COLUMNS
from material_register.db.models.transactions_models.transaction_items_model_in import (
    TransactionItemsModelIn,
)


@pytest.fixture
def model() -> TransactionItemsModelIn:
    return TransactionItemsModelIn(price_suffix="£")


@pytest.fixture
def item() -> dict[str, str | int | float]:
    return {
        "category": "Food",
        "commodity": "Apple",
        "commodityId": 1,
        "unitCount": 2.0,
        "pricePerUnit": 10,
        "commoditySuffix": "kg",
    }


def test_add_item(
    model: TransactionItemsModelIn, item: dict[str, str | int | float]
) -> None:
    model.add_item(item)
    assert model.rowCount() == 1
    assert model.columnCount() == 6


def test_update_item(
    model: TransactionItemsModelIn, item: dict[str, str | int | float]
) -> None:
    model.add_item(item)
    updated_item = {
        "category": "Food",
        "commodity": "Apple",
        "commodityId": 1,
        "unitCount": 5.0,
        "pricePerUnit": 12,
        "commoditySuffix": "kg",
    }
    model.update_item(0, updated_item)
    index_unit = model.index(0, ITEM_MODEL_IN_COLUMNS.index("unitCount"))
    assert model.data(index_unit, Qt.ItemDataRole.DisplayRole) == "5,0 kg"
    index_price = model.index(0, ITEM_MODEL_IN_COLUMNS.index("pricePerUnit"))
    assert model.data(index_price, Qt.ItemDataRole.DisplayRole) == "12,0 £"
    index_total = model.index(0, ITEM_MODEL_IN_COLUMNS.index("totalPrice"))
    assert model.data(index_total, Qt.ItemDataRole.DisplayRole) == "60,0 £"


def test_total_price_calculation(
    model: TransactionItemsModelIn, item: dict[str, str | int | float]
) -> None:
    model.add_item(item)
    assert model._calculate_total_price() == 20.0


def test_total_price_rounding(
    model: TransactionItemsModelIn,
) -> None:
    item = {
        "category": "Food",
        "commodity": "Apple",
        "commodityId": 1,
        "unitCount": 0.2,
        "pricePerUnit": 0.3,
        "commoditySuffix": "kg",
    }
    model.add_item(item)
    model.add_item(item)
    assert (
        model.data(
            model.index(0, ITEM_MODEL_IN_COLUMNS.index("totalPrice")),
            Qt.ItemDataRole.UserRole,
        )
        == 0.1
    )
    assert (
        model.data(
            model.index(1, ITEM_MODEL_IN_COLUMNS.index("totalPrice")),
            Qt.ItemDataRole.UserRole,
        )
        == 0.1
    )
    assert model._calculate_total_price() == 0.2


def test_display_total_price(
    model: TransactionItemsModelIn, item: dict[str, str | int | float]
) -> None:
    model.add_item(item)
    index = model.index(0, ITEM_MODEL_IN_COLUMNS.index("totalPrice"))
    value = model.data(index, Qt.ItemDataRole.DisplayRole)
    assert "20,0 £" in value


def test_display_unit_with_suffix(
    model: TransactionItemsModelIn, item: dict[str, str | int | float]
) -> None:
    model.add_item(item)
    index = model.index(0, ITEM_MODEL_IN_COLUMNS.index("unitCount"))
    value = model.data(index, Qt.ItemDataRole.DisplayRole)
    assert value == "2,0 kg"


def test_get_data(
    model: TransactionItemsModelIn, item: dict[str, str | int | float]
) -> None:
    model.add_item(item)
    result = model.get_data()
    assert len(result) == 1
    assert result[0].commodity_id == 1
    assert result[0].unit_count == 2
    assert result[0].price_per_unit == 10
