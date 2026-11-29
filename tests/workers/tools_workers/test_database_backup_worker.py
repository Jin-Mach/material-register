import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from material_register.workers.tools_workers.database_backup_worker import (
    DatabaseBackupWorker,
)


def test_find_missing_backup_when_backup_directory_is_empty(tmp_path: Path) -> None:
    backup_path = tmp_path / "backup"
    backup_path.mkdir()
    result = DatabaseBackupWorker._find_missing_backup(
        backup_path, datetime(2026, 2, 15, tzinfo=UTC)
    )
    assert result == (2025, None)


def test_find_missing_backup_when_year_backup_is_missing(tmp_path: Path) -> None:
    backup_path = tmp_path / "backup"
    backup_path.mkdir()
    result = DatabaseBackupWorker._find_missing_backup(
        backup_path, datetime(2026, 5, 15, tzinfo=UTC)
    )
    assert result == (2025, None)


def test_find_missing_backup_in_january(tmp_path: Path) -> None:
    backup_path = tmp_path / "backup"
    previous_year_path = backup_path / "2025"
    previous_year_path.mkdir(parents=True)
    (previous_year_path / "backup_2025.db").touch()
    result = DatabaseBackupWorker._find_missing_backup(
        backup_path, datetime(2026, 1, 15, tzinfo=UTC)
    )
    assert result == (None, None)


def test_find_missing_backup_when_month_backup_is_missing(tmp_path: Path) -> None:
    backup_path = tmp_path / "backup"
    previous_year_path = backup_path / "2025"
    current_year_path = backup_path / "2026"
    previous_year_path.mkdir(parents=True)
    current_year_path.mkdir()
    (previous_year_path / "backup_2025.db").touch()
    result = DatabaseBackupWorker._find_missing_backup(
        backup_path, datetime(2026, 5, 15, tzinfo=UTC)
    )
    assert result == (2026, 4)


def test_find_missing_backup_when_month_backup_exists(tmp_path: Path) -> None:
    backup_path = tmp_path / "backup"
    previous_year_path = backup_path / "2025"
    current_year_path = backup_path / "2026"
    previous_year_path.mkdir(parents=True)
    current_year_path.mkdir()
    (previous_year_path / "backup_2025.db").touch()
    (current_year_path / "04.db").touch()
    result = DatabaseBackupWorker._find_missing_backup(
        backup_path, datetime(2026, 5, 15, tzinfo=UTC)
    )
    assert result == (None, None)


def test_find_missing_backup_in_december(tmp_path: Path) -> None:
    backup_path = tmp_path / "backup"
    previous_year_path = backup_path / "2025"
    current_year_path = backup_path / "2026"
    previous_year_path.mkdir(parents=True)
    current_year_path.mkdir()
    (previous_year_path / "backup_2025.db").touch()
    result = DatabaseBackupWorker._find_missing_backup(
        backup_path, datetime(2026, 12, 15, tzinfo=UTC)
    )
    assert result == (2026, 11)


def test_find_missing_backup_when_current_year_directory_is_missing(
    tmp_path: Path,
) -> None:
    backup_path = tmp_path / "backup"
    previous_year_path = backup_path / "2025"
    previous_year_path.mkdir(parents=True)
    (previous_year_path / "backup_2025.db").touch()
    result = DatabaseBackupWorker._find_missing_backup(
        backup_path, datetime(2026, 5, 15, tzinfo=UTC)
    )
    assert result == (2026, 4)


def test_run_creates_backup_from_read_only_connection(tmp_path: Path) -> None:
    database_path = tmp_path / "material_register.db"
    backup_folder = tmp_path / "backup"
    backup_folder.mkdir()
    with closing(sqlite3.connect(database_path)) as database:
        with database:
            database.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY)")
            database.execute("CREATE TABLE categories (id INTEGER PRIMARY KEY)")
            database.execute("CREATE TABLE commodities (id INTEGER PRIMARY KEY)")
            database.execute("CREATE TABLE transactions (id INTEGER PRIMARY KEY)")
            database.execute("INSERT INTO customers DEFAULT VALUES")
    worker = DatabaseBackupWorker(tmp_path)
    errors = []
    worker.error.connect(errors.append)
    worker.run()
    assert not errors
    backup_paths = list(backup_folder.rglob("*.db"))
    assert len(backup_paths) == 1
    with closing(sqlite3.connect(backup_paths[0])) as backup:
        with backup:
            assert backup.execute("SELECT COUNT(*) FROM customers").fetchone() == (1,)
