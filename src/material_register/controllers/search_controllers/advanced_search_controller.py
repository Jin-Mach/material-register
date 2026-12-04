from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QThread, QTimer
from PySide6.QtWidgets import QDialog, QWidget

from material_register.domain.advanced_search_dataclass import (
    AdvancedSearchDataclass,
    MaterialFiltersDataclass,
)
from material_register.domain.search_dataclass import SearchResultsDataclass
from material_register.providers.performance_provider import PerformanceProvider
from material_register.services.error_handler import ErrorHandler
from material_register.services.search_service.search_manager import SearchManager
from material_register.ui.config.ui_constants import LOG_LEVEL_CRITICAL, LOGGER_DB
from material_register.ui.dialogs.advanced_search_dialog import AdvancedSearchDialog
from material_register.ui.dialogs.error_dialog import ErrorDialog
from material_register.ui.dialogs.message_boxes import MessageBoxes
from material_register.ui.helpers.border_animation import BorderAnimation
from material_register.workers.advanced_search_worker import AdvancedSearchWorker

if TYPE_CHECKING:
    from material_register.ui.search.search_widget import SearchWidget


class AdvancedSearchController(QObject):
    def __init__(self, search_widget: "SearchWidget") -> None:
        super().__init__(search_widget)
        self.search_widget = search_widget
        self.worker = None
        self.thread = None
        self._is_thread_running = False
        self.border_animation = None
        self._filters = None
        self._material_filters = None
        self._last_filters = []
        self._last_material_filters = MaterialFiltersDataclass(
            operator="AND",
            filters=[],
        )
        self._refresh = False
        self._refresh_exists = False

    def start_advanced_filter(self, refresh: bool = False) -> None:
        if self.thread is not None or self.worker is not None:
            if refresh:
                self._refresh_exists = True
            return
        self._refresh = refresh
        filters = self._last_filters
        material_filters = self._last_material_filters
        if not self._refresh:
            dialog = AdvancedSearchDialog(self.search_widget)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            filters, material_filters = dialog.get_advanced_filters()
            if not filters and not material_filters.filters:
                return
        self.search_widget.search_actions_widget.set_search_buttons_state(True)
        self.border_animation = BorderAnimation(
            self.search_widget.transactions_group_box
        )
        self.border_animation.start_animation()
        self._filters = filters
        self._material_filters = material_filters
        self._start_worker(filters, material_filters)

    def start_history_filter(
        self,
        filters: list[AdvancedSearchDataclass] | None = None,
        material_filters: MaterialFiltersDataclass | None = None,
        refresh: bool = False,
    ) -> None:
        if self.thread is not None or self.worker is not None:
            if refresh:
                self._refresh_exists = True
            return
        self._refresh = refresh
        if refresh:
            filters = self._last_filters
            material_filters = self._last_material_filters
        filters = filters or []
        material_filters = material_filters or MaterialFiltersDataclass(
            operator="AND",
            filters=[],
        )
        if not filters and not material_filters.filters:
            return
        self.search_widget.stacked_widget.setCurrentWidget(self.search_widget)
        self.search_widget.search_actions_widget.set_search_buttons_state(True)
        self.border_animation = BorderAnimation(
            self.search_widget.transactions_group_box
        )
        self.border_animation.start_animation()
        self._filters = filters
        self._material_filters = material_filters
        self._start_worker(filters, material_filters)

    def _start_worker(
        self,
        filters: list[AdvancedSearchDataclass],
        material_filters: MaterialFiltersDataclass,
    ) -> None:
        self._is_thread_running = True
        self.thread = QThread()
        self.worker = AdvancedSearchWorker(filters, material_filters)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.error.connect(self._search_error)
        self.worker.finished.connect(self._search_ok)
        self.thread.start()

    def _search_error(self, error: str) -> None:
        self._clean_thread()
        QTimer.singleShot(100, lambda: self._finish_search(error=error))

    def _search_ok(self, results: SearchResultsDataclass) -> None:
        self._clean_thread()
        QTimer.singleShot(100, lambda: self._finish_search(results=results))

    def _check_finish(self) -> None:
        if self.border_animation is None:
            return
        self.border_animation.search_finished = True
        if self.border_animation.progress >= self.border_animation.width():
            self._cleanup_border_animation()
        else:
            self.border_animation.finished.connect(self._cleanup_border_animation)

    def _cleanup_border_animation(self) -> None:
        if self.border_animation is None:
            return
        self.border_animation.stop_animation()
        self.border_animation.deleteLater()
        self.border_animation = None
        self.search_widget.search_actions_widget.set_search_buttons_state(False)

    def _clean_thread(self) -> None:
        self.thread.quit()
        self.thread.wait()
        self.worker.deleteLater()
        self.thread.deleteLater()

    def _reset_variables(self) -> None:
        self.worker = None
        self.thread = None
        self._is_thread_running = False

    def _finish_search(
        self,
        results: SearchResultsDataclass | None = None,
        error: str | None = None,
    ) -> None:
        self._check_finish()
        self._reset_variables()
        start = PerformanceProvider.start()
        try:
            if error is not None:
                AdvancedSearchController._handle_search_error(
                    error,
                    f"{self.__class__.__name__}._search_error",
                    self.search_widget,
                )
                return
            if results is None:
                AdvancedSearchController._handle_search_error(
                    "SearchResultsDataclass is None",
                    f"{self.__class__.__name__}._search_error",
                    self.search_widget,
                )
                return
            if len(results.transactions) == 0 and not self._refresh:
                self.search_widget.search_actions_widget.search_line_edit.selectAll()
                self.search_widget.search_actions_widget.search_line_edit.setFocus()
                MessageBoxes.show_error(self.search_widget, "NO_RESULTS", "WARNING")
                return
            if len(results.transactions) == 0 and self._refresh:
                self.search_widget.search_transactions_model.load_data([])
                self.search_widget.search_material_model.load_data([])
                self.search_widget.set_count_text(0, results.transactions_count)
                self.search_widget.set_price_text(results.transactions_total_amount)
                self.search_widget.search_detail_widget.reset_data()
                return
            self._last_filters = self._filters
            self._last_material_filters = self._material_filters
            self._filters = None
            self._material_filters = None
            SearchManager.setup_last_controller(self.__class__.__name__)
            self.search_widget.search_actions_widget.reset_filters_widgets()
            self.search_widget.search_detail_widget.reset_data()
            self.search_widget.search_detail_widget.tab_widget.setCurrentIndex(0)
            self.search_widget.search_tab_widget.setCurrentIndex(0)
            transactions = results.transactions
            transactions_count = results.transactions_count
            transactions_amount = results.transactions_total_amount
            materials = results.materials
            self.search_widget.search_transactions_model.load_data(transactions)
            self.search_widget.set_count_text(len(transactions), transactions_count)
            self.search_widget.set_price_text(transactions_amount)
            self.search_widget.search_material_model.load_data(materials)
        finally:
            PerformanceProvider.stop(start, "ADVANCED_SEARCH_CONTROLLER._finish_search")
            if self._refresh_exists:
                self._refresh_exists = False
                QTimer.singleShot(0, self.refresh_filters_data)

    def refresh_filters_data(self) -> None:
        if self._is_thread_running:
            self._refresh_exists = True
            return
        self.start_advanced_filter(refresh=True)

    def shut_down(self) -> None:
        if self.thread is None:
            return
        self.thread.quit()
        self.thread.wait()

    @staticmethod
    def _handle_search_error(
        error: str, method: str, parent: QWidget, error_key: str = "SEARCH_ERROR"
    ) -> None:
        if not error:
            error = f"Unknown search error: {method}"
        ErrorHandler.handle_error(f"{error}: {method}", LOGGER_DB, LOG_LEVEL_CRITICAL)
        ErrorDialog(parent).show_dialog(error_key, False)
