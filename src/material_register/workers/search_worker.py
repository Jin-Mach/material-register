from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtSql import QSqlDatabase

from material_register.db.config.db_constants import DATABASE_NAME
from material_register.db.create_external_connection import (
    create_external_connection,
)
from material_register.db.queries.basic_database_queries import BasicDatabaseQueries
from material_register.db.queries.search_queries import SearchQueries
from material_register.domain.search_dataclass import SearchResultsDataclass
from material_register.providers.paths_provider import PathsProvider
from material_register.providers.performance_provider import PerformanceProvider


class SearchWorker(QObject):
    finished = Signal(SearchResultsDataclass, bool)
    error = Signal(str)

    def __init__(self, where: str, params: list[str], init: bool = False) -> None:
        super().__init__()
        self.where = where
        self.params = params
        self.init = init
        self.db_connection: QSqlDatabase | None = None

    @Slot()
    def run(self) -> None:
        start = PerformanceProvider.start()
        results_dataclass = None
        try:
            ok, self.db_connection, error = create_external_connection(
                PathsProvider.database / f"{DATABASE_NAME}.db"
                if PathsProvider.database is not None
                else None,
                "search_connection",
            )
            if not ok:
                self.error.emit(error)
                return
            ok, transactions = SearchQueries.load_transactions(
                self.db_connection, self.where, self.params
            )
            if not ok:
                self.error.emit("Transactions search query failed")
                return
            ok, count = BasicDatabaseQueries.get_transactions_count(self.db_connection)
            if not ok:
                self.error.emit("Transactions count query failed")
                return
            ok, amount = SearchQueries.get_total_amount(
                self.db_connection, self.where, self.params
            )
            if not ok:
                self.error.emit("Total amount query failed")
                return
            ok, materials = SearchQueries.load_material(
                self.db_connection, self.where, self.params
            )
            if not ok:
                self.error.emit("Material query failed")
                return
            results_dataclass = SearchResultsDataclass(
                transactions=transactions,
                transactions_count=count,
                transactions_total_amount=amount,
                materials=materials,
            )
        except Exception as e:
            self.error.emit(f"Search failed: {e}")
        finally:
            self._clean_db_connection()
            PerformanceProvider.stop(start, "SEARCH_WORKER.run")
        if results_dataclass is not None:
            self.finished.emit(results_dataclass, self.init)

    def _clean_db_connection(self) -> None:
        if self.db_connection is None:
            return
        connection = self.db_connection.connectionName()
        self.db_connection.close()
        self.db_connection = None
        QSqlDatabase.removeDatabase(connection)
