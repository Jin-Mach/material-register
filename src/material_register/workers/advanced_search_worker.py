from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtSql import QSqlDatabase

from material_register.db.config.db_constants import DATABASE_NAME
from material_register.db.create_external_connection import (
    create_external_connection,
)
from material_register.db.queries.advanced_search_queries import AdvancedSearchQueries
from material_register.db.queries.basic_database_queries import BasicDatabaseQueries
from material_register.domain.advanced_search_dataclass import (
    AdvancedSearchDataclass,
    MaterialFiltersDataclass,
)
from material_register.domain.search_dataclass import SearchResultsDataclass
from material_register.providers.paths_provider import PathsProvider
from material_register.providers.performance_provider import PerformanceProvider
from material_register.services.search_service.advanced_filter_builder import (
    AdvancedFilterBuilder,
)


class AdvancedSearchWorker(QObject):
    finished = Signal(SearchResultsDataclass)
    error = Signal(str)

    def __init__(
        self,
        filters: list[AdvancedSearchDataclass],
        material_filters: MaterialFiltersDataclass,
    ) -> None:
        super().__init__()
        self.filters = filters
        self.material_filters = material_filters
        self.db_connection = None

    @Slot()
    def run(self) -> None:
        start = PerformanceProvider.start()
        results_dataclass = None
        try:
            ok, self.db_connection, error = create_external_connection(
                PathsProvider.database / f"{DATABASE_NAME}.db"
                if PathsProvider.database is not None
                else None,
                "advanced_search_connection",
            )
            if not ok:
                self.error.emit(error)
                return
            transaction_where, transaction_having, transaction_count = (
                AdvancedFilterBuilder.create_advanced_filter(
                    self.filters, self.material_filters
                )
            )
            ok, transactions = AdvancedSearchQueries.load_transactions(
                self.db_connection,
                transaction_where,
                transaction_having,
                transaction_count,
            )
            if not ok:
                self.error.emit("Transactions advanced search query failed")
                return
            ok, count = BasicDatabaseQueries.get_transactions_count(self.db_connection)
            if not ok:
                self.error.emit("Transactions count query failed")
                return
            amount_where, amount_having, amount_count = (
                AdvancedFilterBuilder.create_advanced_filter(
                    self.filters, self.material_filters, amount_having=True
                )
            )
            ok, amount = AdvancedSearchQueries.get_total_amount(
                self.db_connection, amount_where, amount_having, amount_count
            )
            if not ok:
                self.error.emit("Total amount query failed")
                return
            material_where, material_having, material_params = (
                AdvancedFilterBuilder.create_advanced_filter(
                    self.filters, self.material_filters, material_having=True
                )
            )
            ok, materials = AdvancedSearchQueries.load_material(
                self.db_connection,
                material_where,
                material_having,
                material_params,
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
            self.error.emit(f"Advanced search failed: {e}")
        finally:
            self._clean_db_connection()
            PerformanceProvider.stop(start, "ADVANCED_SEARCH_WORKER.run")
        if results_dataclass is not None:
            self.finished.emit(results_dataclass)

    def _clean_db_connection(self) -> None:
        if self.db_connection is None:
            return
        connection = self.db_connection.connectionName()
        self.db_connection.close()
        self.db_connection = None
        QSqlDatabase.removeDatabase(connection)
