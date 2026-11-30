import uuid

import pytest
from PySide6.QtSql import QSqlDatabase, QSqlQuery

from material_register.domain.transaction_item_dataclass import TransactionItem
from material_register.services.transactions_service import TransactionsService


@pytest.fixture
def connection() -> QSqlDatabase:
    connection_name = f"test_transactions_service_{uuid.uuid4().hex}"
    conn = QSqlDatabase.addDatabase("QSQLITE", connection_name)
    conn.setDatabaseName(":memory:")
    conn.open()
    query = QSqlQuery(conn)
    query.exec("PRAGMA foreign_keys = ON")
    return conn


@pytest.fixture
def transaction_schema(connection: QSqlDatabase) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            customer_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            payment_type TEXT,
            is_invoiced INTEGER NOT NULL DEFAULT 0,
            notes TEXT
        )
    """)


@pytest.fixture
def items_schema(connection: QSqlDatabase) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        CREATE TABLE transaction_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id INTEGER NOT NULL,
            commodity_id INTEGER NOT NULL,
            unit_count REAL NOT NULL,
            price_per_unit REAL NOT NULL,
            FOREIGN KEY(transaction_id)
                REFERENCES transactions(id)
                ON DELETE CASCADE
        )
    """)


@pytest.fixture
def inventory_schema(connection: QSqlDatabase) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        CREATE TABLE inventory (
            commodity_id INTEGER PRIMARY KEY,
            stock REAL NOT NULL
        )
    """)
    query.exec("""
        INSERT INTO inventory (commodity_id, stock)
        VALUES (2, 0)
    """)


@pytest.fixture
def old_dialog_data() -> dict[str, str | int]:
    return {
        "transaction_type": "IN",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "old notes",
    }


@pytest.fixture
def old_items_data() -> list[TransactionItem]:
    return [
        TransactionItem(
            commodity_id=2,
            unit_count=10,
            price_per_unit=5,
        )
    ]


def test_update_transaction_when_transaction_fails(
    connection: QSqlDatabase,
) -> None:
    connection.close()
    result = TransactionsService.update_transaction(
        connection,
        1,
        {},
        {},
        [],
        [],
    )
    assert result == (False, "Failed to start transaction", False)


@pytest.mark.parametrize(
    "column_name,new_value",
    [
        ("customer_id", 2),
        ("payment_type", "CARD"),
        ("notes", "new notes"),
    ],
)
def test_update_transaction_header_changes(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
    old_dialog_data: dict[str, str | int],
    old_items_data: list[TransactionItem],
    column_name: str,
    new_value: int | str,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, payment_type, notes
        )
        VALUES (1, 'IN', 1, 'CASH', 'old notes')
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        )
        VALUES (1, 2, 10, 5)
    """)
    query.exec("""
        UPDATE inventory
        SET stock = 10
        WHERE commodity_id = 2
    """)
    new_dialog_data = old_dialog_data.copy()
    new_dialog_data[column_name] = new_value
    new_items_data = [
        TransactionItem(
            commodity_id=2,
            unit_count=10,
            price_per_unit=5,
        )
    ]
    ok, error, changed = TransactionsService.update_transaction(
        connection,
        1,
        new_dialog_data,
        old_dialog_data,
        new_items_data,
        old_items_data,
    )
    assert ok is True
    assert error == ""
    assert changed is True
    query.exec("""
        SELECT type, customer_id, payment_type, notes
        FROM transactions
        WHERE id = 1
    """)
    assert query.next()
    transaction_type = query.value(0)
    customer_id = query.value(1)
    payment_type = query.value(2)
    notes = query.value(3)
    assert transaction_type == "IN"
    if column_name == "customer_id":
        assert customer_id == 2
    else:
        assert customer_id == 1
    if column_name == "payment_type":
        assert payment_type == "CARD"
    else:
        assert payment_type == "CASH"
    if column_name == "notes":
        assert notes == "new notes"
    else:
        assert notes == "old notes"


def test_create_transaction_in_success(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    dialog_data = {
        "transaction_type": "IN",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "creation test",
    }
    items = [
        TransactionItem(
            commodity_id=2,
            unit_count=5,
            price_per_unit=10,
        )
    ]
    ok, error = TransactionsService.create_transaction(connection, dialog_data, items)
    assert ok is True
    assert error == ""
    query = QSqlQuery(connection)
    query.exec("SELECT COUNT(*) FROM transactions")
    assert query.next()
    assert query.value(0) == 1
    query.exec("SELECT commodity_id, unit_count, price_per_unit FROM transaction_items")
    assert query.next()
    assert query.value(0) == 2
    assert float(query.value(1)) == 5.0
    assert float(query.value(2)) == 10.0
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 5.0


def test_create_transaction_out_success(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        UPDATE inventory
        SET stock = 10
        WHERE commodity_id = 2
    """)

    dialog_data = {
        "transaction_type": "OUT",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "out creation test",
    }
    items = [
        TransactionItem(
            commodity_id=2,
            unit_count=5,
            price_per_unit=10,
        )
    ]

    ok, error = TransactionsService.create_transaction(
        connection,
        dialog_data,
        items,
    )
    assert ok is True
    assert error == ""
    query.exec("SELECT COUNT(*) FROM transactions")
    assert query.next()
    assert query.value(0) == 1
    query.exec("""
        SELECT type
        FROM transactions
    """)
    assert query.next()
    assert query.value(0) == "OUT"
    query.exec("""
        SELECT commodity_id, unit_count, price_per_unit
        FROM transaction_items
    """)
    assert query.next()
    assert query.value(0) == 2
    assert float(query.value(1)) == 5.0
    assert float(query.value(2)) == 10.0
    query.exec("""
        SELECT stock
        FROM inventory
        WHERE commodity_id = 2
    """)
    assert query.next()
    assert float(query.value(0)) == 5.0


def test_create_transaction_invalid_transfer_type_rolls_back(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    dialog_data = {
        "transaction_type": "BAD_TYPE",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "invalid transfer",
    }
    items = [
        TransactionItem(
            commodity_id=2,
            unit_count=3,
            price_per_unit=7,
        )
    ]
    ok, error = TransactionsService.create_transaction(connection, dialog_data, items)
    assert ok is False
    assert "Invalid transfer type" in error
    query = QSqlQuery(connection)
    query.exec("SELECT COUNT(*) FROM transactions")
    assert query.next()
    assert query.value(0) == 0
    query.exec("SELECT COUNT(*) FROM transaction_items")
    assert query.next()
    assert query.value(0) == 0
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 0.0


def test_create_transaction_invalid_item_rolls_back_previous_changes(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    dialog_data = {
        "transaction_type": "IN",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "rollback test",
    }
    items = [
        TransactionItem(commodity_id=2, unit_count=3, price_per_unit=7),
        TransactionItem(commodity_id=2, unit_count=2, price_per_unit=None),
    ]

    ok, error = TransactionsService.create_transaction(connection, dialog_data, items)

    assert ok is False
    assert error
    query = QSqlQuery(connection)
    query.exec("SELECT COUNT(*) FROM transactions")
    assert query.next()
    assert query.value(0) == 0
    query.exec("SELECT COUNT(*) FROM transaction_items")
    assert query.next()
    assert query.value(0) == 0
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 0.0


def test_update_transaction_no_changes(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
    old_dialog_data: dict[str, str | int],
    old_items_data: list[TransactionItem],
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            1, 'IN', 1, datetime('now'), 'CASH', 'old notes'
        )
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES (
            1, 2, 10, 5
        )
    """)
    query.exec("UPDATE inventory SET stock = 10 WHERE commodity_id = 2")
    new_dialog_data = old_dialog_data.copy()
    new_items_data = old_items_data.copy()
    ok, error, changed = TransactionsService.update_transaction(
        connection, 1, new_dialog_data, old_dialog_data, new_items_data, old_items_data
    )
    assert ok is True
    assert error == ""
    assert changed is False
    query.exec("SELECT COUNT(*) FROM transactions")
    assert query.next()
    assert query.value(0) == 1
    query.exec("SELECT COUNT(*) FROM transaction_items")
    assert query.next()
    assert query.value(0) == 1
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 10.0


def test_update_transaction_items_change_updates_inventory(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            1, 'IN', 1, datetime('now'), 'CASH', 'old'
        )
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES (
            1, 2, 2, 5
        )
    """)
    query.exec("UPDATE inventory SET stock = 5 WHERE commodity_id = 2")
    old_items = [TransactionItem(commodity_id=2, unit_count=2, price_per_unit=5)]
    new_items = [TransactionItem(commodity_id=2, unit_count=5, price_per_unit=5)]
    dialog_old = {
        "transaction_type": "IN",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "old",
    }
    dialog_new = dialog_old.copy()
    ok, error, changed = TransactionsService.update_transaction(
        connection, 1, dialog_new, dialog_old, new_items, old_items
    )
    assert ok is True
    assert error == ""
    assert changed is True
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 8.0


def test_update_transaction_items_aggregated_change(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            1, 'IN', 1, datetime('now'), 'CASH', 'agg'
        )
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES (1, 2, 2, 5), (1, 2, 3, 5)
    """)
    query.exec("UPDATE inventory SET stock = 10 WHERE commodity_id = 2")
    old_items = [
        TransactionItem(commodity_id=2, unit_count=2, price_per_unit=5),
        TransactionItem(commodity_id=2, unit_count=3, price_per_unit=5),
    ]
    new_items = [
        TransactionItem(commodity_id=2, unit_count=1, price_per_unit=5),
        TransactionItem(commodity_id=2, unit_count=1, price_per_unit=5),
    ]
    dialog_old = {
        "transaction_type": "IN",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "agg",
    }
    dialog_new = dialog_old.copy()
    ok, error, changed = TransactionsService.update_transaction(
        connection, 1, dialog_new, dialog_old, new_items, old_items
    )
    assert ok is True
    assert error == ""
    assert changed is True
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 7.0


def test_update_transaction_changes_commodity_and_quantity(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            1, 'IN', 1, datetime('now'), 'CASH', 'test'
        )
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES (
            1, 1, 10, 5
        )
    """)
    query.exec("""
        INSERT OR REPLACE INTO inventory (commodity_id, stock)
        VALUES (1, 10)
    """)
    query.exec("""
        INSERT OR REPLACE INTO inventory (commodity_id, stock)
        VALUES (2, 0)
    """)
    old_items = [TransactionItem(commodity_id=1, unit_count=10, price_per_unit=5)]
    new_items = [TransactionItem(commodity_id=2, unit_count=20, price_per_unit=7.5)]

    dialog_old = {
        "transaction_type": "IN",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "test",
    }
    dialog_new = dialog_old.copy()
    ok, error, changed = TransactionsService.update_transaction(
        connection, 1, dialog_new, dialog_old, new_items, old_items
    )
    assert ok is True
    assert error == ""
    assert changed is True
    query.exec("""
        SELECT commodity_id, unit_count, price_per_unit
        FROM transaction_items
        WHERE transaction_id = 1
    """)
    assert query.next()
    assert query.value(0) == 2
    assert float(query.value(1)) == 20.0
    assert float(query.value(2)) == 7.5
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 1")
    assert query.next()
    assert float(query.value(0)) == 0.0
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 20.0


def test_update_transaction_remove_all_items(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            1, 'IN', 1, datetime('now'), 'CASH', 'remove'
        )
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES (
            1, 2, 4, 5
        )
    """)
    query.exec("UPDATE inventory SET stock = 10 WHERE commodity_id = 2")
    old_items = [TransactionItem(commodity_id=2, unit_count=4, price_per_unit=5)]
    new_items = []
    dialog_old = {
        "transaction_type": "IN",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "remove",
    }
    dialog_new = dialog_old.copy()
    ok, error, changed = TransactionsService.update_transaction(
        connection, 1, dialog_new, dialog_old, new_items, old_items
    )
    assert ok is True
    assert error == ""
    assert changed is True
    query.exec("SELECT COUNT(*) FROM transaction_items")
    assert query.next()
    assert query.value(0) == 0
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 6.0


def test_update_transaction_invalid_item_rolls_back_previous_changes(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, payment_type, is_invoiced, notes
        ) VALUES (1, 'IN', 1, 'CASH', 0, 'original')
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES (1, 2, 10, 5)
    """)
    query.exec("UPDATE inventory SET stock = 10 WHERE commodity_id = 2")
    old_dialog_data = {
        "transaction_type": "IN",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "original",
    }
    new_dialog_data = old_dialog_data.copy()
    new_dialog_data["notes"] = "updated"
    old_items = [TransactionItem(commodity_id=2, unit_count=10, price_per_unit=5)]
    new_items = [
        TransactionItem(commodity_id=2, unit_count=3, price_per_unit=7),
        TransactionItem(commodity_id=2, unit_count=2, price_per_unit=None),
    ]

    ok, error, changed = TransactionsService.update_transaction(
        connection,
        1,
        new_dialog_data,
        old_dialog_data,
        new_items,
        old_items,
    )

    assert ok is False
    assert error
    assert changed is False
    query.exec("""
        SELECT type, customer_id, payment_type, is_invoiced, notes
        FROM transactions
        WHERE id = 1
    """)
    assert query.next()
    transaction_values = []
    for index in range(5):
        transaction_values.append(query.value(index))
    assert tuple(transaction_values) == (
        "IN",
        1,
        "CASH",
        0,
        "original",
    )
    query.exec("""
        SELECT commodity_id, unit_count, price_per_unit
        FROM transaction_items
        WHERE transaction_id = 1
    """)
    assert query.next()
    item_values = []
    for index in range(3):
        item_values.append(float(query.value(index)))
    assert tuple(item_values) == (2.0, 10.0, 5.0)
    assert not query.next()
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 10.0


def test_update_transaction_inventory_failure_rolls_back_all_changes(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, payment_type, is_invoiced, notes
        ) VALUES (1, 'IN', 1, 'CASH', 0, 'original')
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES (1, 2, 2, 5), (1, 3, 3, 7)
    """)
    query.exec("""
        INSERT INTO inventory (commodity_id, stock)
        VALUES (3, 80)
    """)
    query.exec("UPDATE inventory SET stock = 50 WHERE commodity_id = 2")
    query.exec("""
        CREATE TABLE inventory_update_counter (update_count INTEGER NOT NULL)
    """)
    query.exec("INSERT INTO inventory_update_counter VALUES (0)")
    query.exec("""
        CREATE TRIGGER fail_second_inventory_update
        BEFORE UPDATE ON inventory
        BEGIN
            UPDATE inventory_update_counter
            SET update_count = update_count + 1;
            SELECT RAISE(ABORT, 'forced inventory update failure')
            WHERE (SELECT update_count FROM inventory_update_counter) = 2;
        END
    """)
    old_dialog_data = {
        "transaction_type": "IN",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "original",
    }
    new_dialog_data = old_dialog_data.copy()
    new_dialog_data["notes"] = "updated"
    old_items = [
        TransactionItem(commodity_id=2, unit_count=2, price_per_unit=5),
        TransactionItem(commodity_id=3, unit_count=3, price_per_unit=7),
    ]
    new_items = [
        TransactionItem(commodity_id=2, unit_count=5, price_per_unit=6),
        TransactionItem(commodity_id=3, unit_count=7, price_per_unit=8),
    ]
    ok, error, changed = TransactionsService.update_transaction(
        connection,
        1,
        new_dialog_data,
        old_dialog_data,
        new_items,
        old_items,
    )
    assert ok is False
    assert "forced inventory update failure" in error
    assert changed is False
    query.exec("""
        SELECT type, customer_id, payment_type, is_invoiced, notes
        FROM transactions
        WHERE id = 1
    """)
    assert query.next()
    transaction_values = []
    for index in range(5):
        transaction_values.append(query.value(index))
    assert tuple(transaction_values) == (
        "IN",
        1,
        "CASH",
        0,
        "original",
    )
    query.exec("""
        SELECT commodity_id, unit_count, price_per_unit
        FROM transaction_items
        WHERE transaction_id = 1
        ORDER BY commodity_id
    """)
    restored_items = []
    while query.next():
        item_values = []
        for index in range(3):
            item_values.append(float(query.value(index)))
        restored_items.append(tuple(item_values))
    assert restored_items == [(2.0, 2.0, 5.0), (3.0, 3.0, 7.0)]
    query.exec("SELECT commodity_id, stock FROM inventory ORDER BY commodity_id")
    restored_stock = []
    while query.next():
        restored_stock.append((query.value(0), float(query.value(1))))
    assert restored_stock == [(2, 50.0), (3, 80.0)]


def test_update_transaction_out_items_change_updates_inventory(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            1, 'OUT', 1, datetime('now'), 'CASH', 'out update'
        )
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES (
            1, 2, 2, 5
        )
    """)
    query.exec("UPDATE inventory SET stock = 8 WHERE commodity_id = 2")

    old_items = [TransactionItem(commodity_id=2, unit_count=2, price_per_unit=5)]
    new_items = [TransactionItem(commodity_id=2, unit_count=5, price_per_unit=5)]
    dialog_old = {
        "transaction_type": "OUT",
        "customer_id": 1,
        "payment_type": "CASH",
        "is_invoiced": False,
        "notes": "out update",
    }
    dialog_new = dialog_old.copy()
    ok, error, changed = TransactionsService.update_transaction(
        connection,
        1,
        dialog_new,
        dialog_old,
        new_items,
        old_items,
    )
    assert ok is True
    assert error == ""
    assert changed is True
    query.exec("""
        SELECT stock
        FROM inventory
        WHERE commodity_id = 2
    """)
    assert query.next()
    assert float(query.value(0)) == 5.0


def test_delete_transaction_in_updates_inventory_and_removes_items(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY,
            name TEXT
        )
    """)
    query.exec("""
        CREATE TABLE commodities (
            id INTEGER PRIMARY KEY,
            name TEXT,
            unit TEXT,
            category_id INTEGER
        )
    """)
    query.exec("INSERT INTO categories (id, name) VALUES (1, 'Cat')")
    query.exec(
        "INSERT INTO commodities (id, name, unit, category_id) VALUES (2, 'Apple', 'kg', 1)"
    )
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            1, 'IN', 1, datetime('now'), 'CASH', 'to_delete'
        )
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES (
            1, 2, 4, 10
        )
    """)
    query.exec("UPDATE inventory SET stock = 10 WHERE commodity_id = 2")
    query.exec("SELECT COUNT(*) FROM transactions")
    assert query.next()
    assert query.value(0) == 1
    query.exec("SELECT COUNT(*) FROM transaction_items")
    assert query.next()
    assert query.value(0) == 1
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 10.0
    ok, error = TransactionsService.delete_transaction(connection, 1, "IN")
    assert ok is True
    assert error == ""
    query.exec("SELECT COUNT(*) FROM transactions")
    assert query.next()
    assert query.value(0) == 0
    query.exec("SELECT COUNT(*) FROM transaction_items")
    assert query.next()
    assert query.value(0) == 0
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 6.0


def test_delete_transaction_out_updates_inventory_and_removes_items(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY,
            name TEXT
        )
    """)
    query.exec("""
        CREATE TABLE commodities (
            id INTEGER PRIMARY KEY,
            name TEXT,
            unit TEXT,
            category_id INTEGER
        )
    """)
    query.exec("INSERT INTO categories (id, name) VALUES (1, 'Cat')")
    query.exec(
        "INSERT INTO commodities (id, name, unit, category_id) "
        "VALUES (2, 'Apple', 'kg', 1)"
    )
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            1, 'OUT', 1, datetime('now'), 'CASH', 'to_delete'
        )
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES (
            1, 2, 4, 10
        )
    """)
    query.exec("UPDATE inventory SET stock = 6 WHERE commodity_id = 2")

    ok, error = TransactionsService.delete_transaction(
        connection,
        1,
        "OUT",
    )
    assert ok is True
    assert error == ""
    query.exec("SELECT COUNT(*) FROM transactions")
    assert query.next()
    assert query.value(0) == 0
    query.exec("SELECT COUNT(*) FROM transaction_items")
    assert query.next()
    assert query.value(0) == 0
    query.exec("""
        SELECT stock
        FROM inventory
        WHERE commodity_id = 2
    """)
    assert query.next()
    assert float(query.value(0)) == 10.0


def test_delete_transaction_foreign_key_failure_rolls_back_inventory(
    connection: QSqlDatabase,
    transaction_schema,
    items_schema,
    inventory_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY,
            name TEXT
        )
    """)
    query.exec("""
        CREATE TABLE commodities (
            id INTEGER PRIMARY KEY,
            name TEXT,
            unit TEXT,
            category_id INTEGER
        )
    """)
    query.exec("INSERT INTO categories (id, name) VALUES (1, 'Cat')")
    query.exec(
        "INSERT INTO commodities (id, name, unit, category_id) "
        "VALUES (2, 'Apple', 'kg', 1)"
    )
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, payment_type, notes
        ) VALUES (1, 'IN', 1, 'CASH', 'keep')
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES (1, 2, 4, 10)
    """)
    query.exec("UPDATE inventory SET stock = 10 WHERE commodity_id = 2")
    query.exec("""
        CREATE TABLE transaction_references (
            transaction_id INTEGER NOT NULL
                REFERENCES transactions(id) ON DELETE RESTRICT
        )
    """)
    query.exec("INSERT INTO transaction_references (transaction_id) VALUES (1)")

    ok, error = TransactionsService.delete_transaction(connection, 1, "IN")

    assert ok is False
    assert error
    query.exec("SELECT COUNT(*) FROM transactions WHERE id = 1")
    assert query.next()
    assert query.value(0) == 1
    query.exec("SELECT COUNT(*) FROM transaction_items WHERE transaction_id = 1")
    assert query.next()
    assert query.value(0) == 1
    query.exec("SELECT stock FROM inventory WHERE commodity_id = 2")
    assert query.next()
    assert float(query.value(0)) == 10.0


def test_transactions_service_helpers_get_amount_and_stock_dict_and_final_dict() -> (
    None
):
    assert TransactionsService._get_amount("IN", 3) == 3
    assert TransactionsService._get_amount("OUT", 3) == -3
    assert TransactionsService._get_amount("IN", 3, negate=True) == -3
    assert TransactionsService._get_amount("OUT", 3, negate=True) == 3
    assert TransactionsService._get_amount("IN", 0) == 0
    items = [
        TransactionItem(commodity_id=1, unit_count=2, price_per_unit=0),
        TransactionItem(commodity_id=1, unit_count=3, price_per_unit=0),
        TransactionItem(commodity_id=2, unit_count=1, price_per_unit=0),
    ]
    stock_dict = TransactionsService._get_stock_dict(items)
    assert stock_dict[1] == 5
    assert stock_dict[2] == 1
    assert TransactionsService._get_stock_dict([]) == {}
    old_items = {1: 5, 2: 2}
    new_items = {1: 2, 3: 4}
    final_in = TransactionsService._get_final_stock_dict(old_items, new_items, "IN")
    assert final_in[1] == -3
    assert final_in[2] == -2
    assert final_in[3] == 4
    final_out = TransactionsService._get_final_stock_dict(old_items, new_items, "OUT")
    assert final_out[1] == 3
    assert final_out[2] == 2
    assert final_out[3] == -4
    no_change = TransactionsService._get_final_stock_dict({1: 2}, {1: 2}, "IN")
    assert no_change == {}
