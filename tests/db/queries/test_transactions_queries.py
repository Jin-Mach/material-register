import uuid

import pytest
from PySide6.QtSql import QSqlDatabase, QSqlQuery

from material_register.db.queries.transactions_queries import TransactionsQueries


@pytest.fixture
def connection() -> QSqlDatabase:
    connection_name = f"test_transactions_queries_{uuid.uuid4().hex}"
    conn = QSqlDatabase.addDatabase("QSQLITE", connection_name)
    conn.setDatabaseName(":memory:")
    conn.open()
    return conn


@pytest.fixture
def schema(connection: QSqlDatabase) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            customer_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            payment_type TEXT,
            notes TEXT,
            is_invoiced INTEGER NOT NULL DEFAULT 0 CHECK(is_invoiced IN (0, 1))
        )
    """)


@pytest.fixture
def filter_schema(connection: QSqlDatabase) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            first_name TEXT,
            last_name TEXT,
            company TEXT,
            company_normalized TEXT,
            first_name_normalized TEXT,
            last_name_normalized TEXT,
            address TEXT,
            address_normalized TEXT,
            document_number TEXT
        )
    """)
    query.exec("""
        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT,
            customer_id INTEGER,
            created_at TEXT,
            payment_type TEXT,
            notes TEXT,
            is_invoiced INTEGER NOT NULL DEFAULT 0 CHECK(is_invoiced IN (0, 1))
        )
    """)
    query.exec("""
        CREATE TABLE commodities (
            id INTEGER PRIMARY KEY,
            unit TEXT
        )
    """)
    query.exec("""
        CREATE TABLE transaction_items (
            transaction_id INTEGER,
            commodity_id INTEGER,
            unit_count INTEGER,
            price_per_unit REAL
        )
    """)


def test_insert_into_transactions(connection: QSqlDatabase, schema) -> None:
    ok, error, transaction_id = TransactionsQueries.insert_into_transactions(
        connection, "IN", 1, "CASH", False, "notes"
    )
    assert ok is True
    assert error == ""
    assert isinstance(transaction_id, int)
    query = QSqlQuery(connection)
    query.exec("""
        SELECT type, customer_id, payment_type, notes, is_invoiced
        FROM transactions
    """)
    assert query.next()
    assert query.value(0) == "IN"
    assert query.value(1) == 1
    assert query.value(2) == "CASH"
    assert query.value(3) == "notes"
    assert query.value(4) == 0


def test_delete_transaction(connection: QSqlDatabase, schema) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            type, customer_id, created_at, payment_type, notes
        ) VALUES (
            'IN', 1, datetime('now'), 'CASH', 'to_delete'
        )
    """)
    query.exec("""
        INSERT INTO transactions (
            type, customer_id, created_at, payment_type, notes
        ) VALUES (
            'IN', 2, datetime('now'), 'CASH', 'not_delete'
        )
    """)
    query.exec("SELECT id FROM transactions ORDER BY id ASC")
    assert query.next()
    id_to_delete = query.value(0)
    assert query.next()
    id_to_check = query.value(0)
    query.exec("SELECT COUNT(*) FROM transactions")
    assert query.next()
    assert query.value(0) == 2
    ok, error = TransactionsQueries.delete_transaction(connection, id_to_delete)
    assert ok is True
    assert error == ""
    query.exec("SELECT COUNT(*) FROM transactions")
    assert query.next()
    assert query.value(0) == 1
    query.exec("SELECT id FROM transactions")
    assert query.next()
    assert query.value(0) == id_to_check


def test_update_transaction(connection: QSqlDatabase, schema) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            type, customer_id, created_at, payment_type, notes
        ) VALUES (
            'IN', 1, datetime('now'), 'CASH', 'old_notes'
        )
    """)
    query.exec("SELECT id FROM transactions")
    assert query.next()
    transaction_id = query.value(0)
    ok, error = TransactionsQueries.update_transaction(
        connection,
        transaction_id,
        "OUT",
        2,
        "TRANSFER",
        False,
        "updated_notes",
    )
    assert ok is True
    assert error == ""
    query.prepare("""
        SELECT type, customer_id, payment_type, notes
        FROM transactions
        WHERE id = ?
    """)
    query.addBindValue(transaction_id)
    query.exec()
    assert query.next()
    assert query.value(0) == "OUT"
    assert query.value(1) == 2
    assert query.value(2) == "TRANSFER"
    assert query.value(3) == "updated_notes"


def test_get_basic_filter_data(connection: QSqlDatabase, filter_schema) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO customers (
            id, first_name, last_name,
            first_name_normalized, last_name_normalized,
            address, address_normalized,
            document_number
        ) VALUES (
            1, 'Jürgen', 'Müller',
            'jurgen', 'muller',
            'Berlin', 'berlin',
            'DOC12345'
        )
    """)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            1, 'IN', 1, datetime('now'), 'CASH', 'some note'
        )
    """)
    query.exec("""
        INSERT INTO customers (
            id, first_name, last_name,
            first_name_normalized, last_name_normalized,
            address, address_normalized,
            document_number
        ) VALUES (
            2, 'John', 'Smith',
            'john', 'smith',
            'London', 'london',
            'DOC99999'
        )
    """)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            2, 'IN', 2, datetime('now'), 'CASH', 'some note'
        )
    """)
    query.exec("""
        INSERT INTO commodities (
            id, unit
        ) VALUES (
            1, 'kg'
        )
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id,
            unit_count, price_per_unit
        ) VALUES
        (1, 1, 10, 5),
        (2, 1, 10, 5)
    """)
    result = TransactionsQueries.get_basic_filter_data(
        connection,
        "IN",
        "2000-01-01 00:00:00",
        "2100-01-01 00:00:00",
    )
    assert isinstance(result, list)
    assert len(result) == 2
    row = result[0]
    assert row.customer_id in (1, 2)
    assert row.transaction_type == "IN"


def test_basic_filter_rounds_item_totals(
    connection: QSqlDatabase,
    filter_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("INSERT INTO commodities (id, unit) VALUES (1, 'kg')")
    query.exec("""
        INSERT INTO transactions (id, type, created_at, payment_type, is_invoiced)
        VALUES
            (1, 'IN', '2025-01-01 10:00:00', 'CASH', 0),
            (2, 'OUT', '2025-01-01 11:00:00', NULL, 0)
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES
            (1, 1, 0.2, 0.3),
            (1, 1, 0.2, 0.3),
            (2, 1, 0.2, 0.3),
            (2, 1, 0.2, 0.3)
    """)
    transactions_in = TransactionsQueries.get_basic_filter_data(
        connection, "IN", "2025-01-01 00:00:00", "2025-01-01 23:59:59"
    )
    transactions_out = TransactionsQueries.get_basic_filter_data(
        connection, "OUT", "2025-01-01 00:00:00", "2025-01-01 23:59:59"
    )
    assert transactions_in is not None
    assert transactions_out is not None
    assert transactions_in[0].total == 0.2
    assert transactions_out[0].total == 0.4


def test_get_basic_filter_data_returns_none_on_query_error(
    connection: QSqlDatabase,
) -> None:
    result = TransactionsQueries.get_basic_filter_data(
        connection,
        "IN",
        "2000-01-01 00:00:00",
        "2100-01-01 00:00:00",
    )
    assert result is None


def test_get_total_price(connection: QSqlDatabase, filter_schema) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            1, 'IN', 1, '2025-01-01 10:00:00', 'CASH', 't1'
        )
    """)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (
            2, 'IN', 2, '2025-01-02 10:00:00', 'CASH', 't2'
        )
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id,
            unit_count, price_per_unit
        ) VALUES
        (1, 1, 2, 10),
        (2, 1, 3, 5)
    """)
    total = TransactionsQueries.get_total_price(
        connection,
        "2025-01-01 00:00:00",
        "2025-12-31 23:59:59",
    )
    assert total == (True, 35.0)


def test_get_total_price_rounds_item_amounts(
    connection: QSqlDatabase,
    filter_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type, notes
        ) VALUES (1, 'IN', 1, '2025-01-01 10:00:00', 'CASH', 't1')
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id, unit_count, price_per_unit
        ) VALUES
            (1, 1, 0.2, 0.3),
            (1, 1, 0.2, 0.3)
    """)
    total = TransactionsQueries.get_total_price(
        connection,
        "2025-01-01 00:00:00",
        "2025-12-31 23:59:59",
    )
    assert total == (True, 0.2)


def test_get_total_price_respects_type_and_date_interval(
    connection: QSqlDatabase,
    filter_schema,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type,
            is_invoiced, notes
        ) VALUES
        (1, 'IN', 1, '2025-01-01 00:00:00', 'CASH', 0, 'at start'),
        (2, 'IN', 2, '2025-01-31 23:59:59', 'TRANSFER', 1, 'at end'),
        (3, 'OUT', 1, '2025-01-15 12:00:00', NULL, 0, 'out'),
        (4, 'IN', 1, '2024-12-31 23:59:59', 'CASH', 0, 'before'),
        (5, 'IN', 2, '2025-02-01 00:00:00', 'TRANSFER', 1, 'after')
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id,
            unit_count, price_per_unit
        ) VALUES
        (1, 1, 2, 10),
        (2, 1, 3, 5),
        (3, 1, 100, 50),
        (4, 1, 30, 1),
        (5, 1, 40, 1)
    """)
    total = TransactionsQueries.get_total_price(
        connection,
        "2025-01-01 00:00:00",
        "2025-01-31 23:59:59",
    )
    assert total == (True, 35.0)


def test_get_total_price_empty_result_returns_zero(
    connection: QSqlDatabase,
    filter_schema,
) -> None:
    total = TransactionsQueries.get_total_price(
        connection,
        "2025-01-01 00:00:00",
        "2025-01-31 23:59:59",
    )
    assert total == (True, 0.0)


@pytest.mark.parametrize(
    ("cash_only", "expected_total"),
    [
        (False, 35.0),
        (True, 20.0),
    ],
)
def test_get_total_price_cash_only(
    connection: QSqlDatabase,
    filter_schema,
    cash_only: bool,
    expected_total: float,
) -> None:
    query = QSqlQuery(connection)
    query.exec("""
        INSERT INTO transactions (
            id, type, customer_id, created_at, payment_type
        ) VALUES
            (1, 'IN', 1, '2025-01-01 10:00:00', 'CASH'),
            (2, 'IN', 2, '2025-01-02 10:00:00', 'TRANSFER')
    """)
    query.exec("""
        INSERT INTO transaction_items (
            transaction_id, commodity_id,
            unit_count, price_per_unit
        ) VALUES
            (1, 1, 2, 10),
            (2, 1, 3, 5)
    """)
    total = TransactionsQueries.get_total_price(
        connection,
        "2025-01-01 00:00:00",
        "2025-12-31 23:59:59",
        cash_only=cash_only,
    )
    assert total == (True, expected_total)
