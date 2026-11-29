from datetime import UTC, datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtSql import QSqlDatabase

from material_register.db.config.db_constants import DATABASE_NAME
from material_register.db.create_external_connection import (
    create_external_connection,
)
from material_register.db.queries.tools_queries.database_backup_queries import (
    DatabaseBackupQueries,
)
from material_register.providers.performance_provider import PerformanceProvider
from material_register.services.database_backup_service import DatabaseBackupService
from material_register.utils.system import is_disk_writable


class DatabaseBackupWorker(QObject):
    finished = Signal()
    backup_created = Signal(str)
    error = Signal(str)

    def __init__(self, database_folder: Path) -> None:
        super().__init__()
        self.database_folder = database_folder
        self.backup_folder = self.database_folder / "backup"
        self.database_path = Path(self.database_folder / DATABASE_NAME).with_suffix(
            ".db"
        )
        self.db_connection: QSqlDatabase | None = None

    @Slot()
    def run(self) -> None:
        start = PerformanceProvider.start()
        try:
            ok, self.db_connection, _ = create_external_connection(
                self.database_path, "database_backup_connection"
            )
            if not ok:
                self.error.emit("BACKUP_FAILED")
                return
            if not DatabaseBackupQueries.has_data(self.db_connection):
                return
            if not is_disk_writable(Path(self.backup_folder)):
                self.error.emit("BACKUP_FAILED")
                return
            self.backup_folder.mkdir(parents=True, exist_ok=True)
            year, month = DatabaseBackupWorker._find_missing_backup(
                self.backup_folder, datetime.now(UTC)
            )
            if year is None and month is None:
                return
            if month is None:
                if not DatabaseBackupService.create_year_backup(
                    self.database_path, year
                ):
                    self.error.emit("BACKUP_FAILED")
                    return
            else:
                if not DatabaseBackupService.create_month_backup(
                    self.database_path, month, year
                ):
                    self.error.emit("BACKUP_FAILED")
                    return
            self.backup_created.emit("BACKUP_CREATED")
        finally:
            self._clean_db_connection()
            self.finished.emit()
            PerformanceProvider.stop(start, "DATABASE_BACKUP_WORKER.run")

    def _clean_db_connection(self) -> None:
        if self.db_connection is None:
            return
        connection_name = self.db_connection.connectionName()
        self.db_connection.close()
        self.db_connection = None
        QSqlDatabase.removeDatabase(connection_name)

    @staticmethod
    def _find_missing_backup(
        backup_folder: Path, current_date: datetime
    ) -> tuple[int | None, int | None]:
        current_year = current_date.year
        current_month = current_date.month
        if not any(backup_folder.iterdir()):
            return current_year - 1, None
        previous_year = current_year - 1
        if not (
            backup_folder / str(previous_year) / f"backup_{previous_year}.db"
        ).exists():
            return previous_year, None
        if current_month == 1:
            return None, None
        current_year_path = backup_folder / str(current_year)
        month = f"{current_month - 1:02}"
        if not (current_year_path / f"{month}.db").exists():
            return current_year, current_month - 1
        return None, None
