from typing import TYPE_CHECKING

from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu

from material_register.db.config.advanced_search_queries_constants import (
    ADVANCED_SEARCH_COLUMNS,
    WHERE_CLAUSE,
)
from material_register.domain.advanced_search_dataclass import (
    AdvancedSearchDataclass,
    MaterialFiltersDataclass,
    MaterialSearchDataclass,
)
from material_register.ui.config.ui_constants import TRANSFER_IN, TRANSFER_OUT
from material_register.utils.formatting_utils import format_date_to_utc

if TYPE_CHECKING:
    from material_register.ui.inventory.inventory_widgets.inventory_history_view import (
        InventoryHistoryView,
    )
    from material_register.ui.inventory.inventory_widgets.inventory_history_widget import (
        InventoryHistoryWidget,
    )


class InventoryHistoryContextMenu(QMenu):
    def __init__(
        self,
        inventory_history_view: "InventoryHistoryView",
        inventory_history_widget: "InventoryHistoryWidget",
    ) -> None:
        super().__init__(inventory_history_view)
        self.inventory_history_view = inventory_history_view
        self.inventory_history_widget = inventory_history_widget
        inventory_widget = self.inventory_history_widget.inventory_widget
        self.stacked_widget = inventory_widget.parent()
        self.inventory_history_controller = (
            inventory_widget.inventory_history_controller
        )
        self._create_ui()
        self._create_connection()
        self.commodity_index = None

    def _create_ui(self) -> None:
        transactions_history_menu = QMenu(self)
        transactions_history_menu.setObjectName("transactionsHistoryMenu")
        self.all_transactions_action = QAction(self)
        self.all_transactions_action.setObjectName("allTransactionsAction")
        self.in_transactions_action = QAction(self)
        self.in_transactions_action.setObjectName("inTransactionsAction")
        self.out_transactions_action = QAction(self)
        self.out_transactions_action.setObjectName("outTransactionsAction")
        transactions_history_menu.addAction(self.all_transactions_action)
        transactions_history_menu.addAction(self.in_transactions_action)
        transactions_history_menu.addAction(self.out_transactions_action)
        self.addMenu(transactions_history_menu)

    def _create_connection(self) -> None:
        self.all_transactions_action.triggered.connect(self._search_all_transactions)
        self.in_transactions_action.triggered.connect(self._search_in_transactions)
        self.out_transactions_action.triggered.connect(self._search_out_transactions)

    def set_ui_texts(self, ui_texts: dict[str, str]) -> None:
        if ui_texts:
            menu = self.findChildren(QMenu)
            actions = self.findChildren(QAction)
            widgets = menu + actions
            for widget in widgets:
                key = widget.objectName() + "Text"
                if key in ui_texts:
                    if isinstance(widget, QMenu):
                        widget.setTitle(ui_texts[key])
                    if isinstance(widget, QAction):
                        widget.setText(ui_texts[key])

    def set_commodity_index(self, index: QModelIndex) -> None:
        self.commodity_index = index

    def _search_all_transactions(self) -> None:
        self._get_filters_data()

    def _search_in_transactions(self) -> None:
        self._get_filters_data(TRANSFER_IN)

    def _search_out_transactions(self) -> None:
        self._get_filters_data(TRANSFER_OUT)

    def _get_filters_data(self, transaction_type: str | None = None) -> None:
        if not self.stacked_widget or self.commodity_index is None:
            return
        search_widget = self.stacked_widget.search_widget
        if search_widget is None:
            return
        commodity_id = self.inventory_history_controller.commodity_id
        model = self.inventory_history_view.model()
        date = model.data(self.commodity_index, Qt.ItemDataRole.UserRole)
        from_date = format_date_to_utc(date)
        to_date = format_date_to_utc(date, end_of_day=True)
        if commodity_id <= 0:
            return
        filters = [
            AdvancedSearchDataclass(
                clause=WHERE_CLAUSE,
                column_name=ADVANCED_SEARCH_COLUMNS["transaction_created_at"],
                query="BETWEEN ? AND ?",
                value=(from_date, to_date),
            )
        ]
        if transaction_type is not None:
            filters.append(
                AdvancedSearchDataclass(
                    clause=WHERE_CLAUSE,
                    column_name=ADVANCED_SEARCH_COLUMNS["transaction_type"],
                    query="= ?",
                    value=transaction_type,
                )
            )
        material_filters = MaterialFiltersDataclass(
            operator="AND",
            filters=[
                MaterialSearchDataclass(
                    commodity_id=commodity_id,
                )
            ],
        )
        search_widget.advanced_search_controller.start_history_filter(
            filters, material_filters
        )
