from typing import TYPE_CHECKING

from PySide6.QtCore import QModelIndex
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

if TYPE_CHECKING:
    from material_register.ui.inventory.inventory_widget import InventoryWidget
    from material_register.ui.inventory.inventory_widgets.inventory_view import (
        InventoryView,
    )


class InventoryContextMenu(QMenu):
    def __init__(
        self, inventory_view: "InventoryView", inventory_widget: "InventoryWidget"
    ) -> None:
        super().__init__(inventory_view)
        self.inventory_widget = inventory_widget
        self.stacked_widget = self.inventory_widget.parent()
        self.inventory_controller = self.inventory_widget.inventory_controller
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
        commodity_id = self.inventory_controller.get_id_from_index(self.commodity_index)
        if commodity_id <= 0:
            return
        filters = []
        if transaction_type is not None:
            filters = [
                AdvancedSearchDataclass(
                    clause=WHERE_CLAUSE,
                    column_name=ADVANCED_SEARCH_COLUMNS["transaction_type"],
                    query="= ?",
                    value=transaction_type,
                )
            ]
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
