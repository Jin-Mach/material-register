from typing import TYPE_CHECKING

from PySide6.QtCore import QModelIndex
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu

from material_register.db.config.advanced_search_queries_constants import (
    ADVANCED_SEARCH_COLUMNS,
    WHERE_CLAUSE,
)
from material_register.domain.advanced_search_dataclass import AdvancedSearchDataclass
from material_register.ui.config.ui_constants import TRANSFER_IN, TRANSFER_OUT

if TYPE_CHECKING:
    from material_register.ui.customers.customers_widget import CustomersWidget
    from material_register.ui.customers.customers_widgets.customers_view import (
        CustomersView,
    )


class CustomersContextMenu(QMenu):
    def __init__(
        self,
        customers_view: "CustomersView",
        customers_widget: "CustomersWidget",
    ) -> None:
        super().__init__(customers_view)
        self.customers_widget = customers_widget
        self.stacked_widget = self.customers_widget.parent()
        self.customers_controller = customers_widget.customers_controller
        self._create_ui()
        self._create_connection()
        self.customer_index: QModelIndex | None = None

    def _create_ui(self) -> None:
        self.update_customer_action = QAction(self)
        self.update_customer_action.setObjectName("updateCustomerAction")
        self.active_customer_action = QAction(self)
        self.active_customer_action.setObjectName("activeCustomerAction")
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
        self.addAction(self.update_customer_action)
        self.addAction(self.active_customer_action)
        self.addSeparator()
        self.addMenu(transactions_history_menu)

    def _create_connection(self) -> None:
        self.update_customer_action.triggered.connect(self._update_customer)
        self.active_customer_action.triggered.connect(self._change_customer_active)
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

    def set_customer_index(self, index: QModelIndex) -> None:
        self.customer_index = index

    def _update_customer(self) -> None:
        if self.customer_index is None:
            return
        self.customers_controller.update_customer(self.customer_index)

    def _change_customer_active(self) -> None:
        if self.customer_index is None:
            return
        self.customers_controller.change_customer_active(self.customer_index)

    def _search_all_transactions(self) -> None:
        self._get_filters_data()

    def _search_in_transactions(self) -> None:
        self._get_filters_data(TRANSFER_IN)

    def _search_out_transactions(self) -> None:
        self._get_filters_data(TRANSFER_OUT)

    def _get_filters_data(self, transaction_type: str | None = None) -> None:
        if not self.stacked_widget or self.customer_index is None:
            return
        search_widget = self.stacked_widget.search_widget
        if search_widget is None:
            return
        customer_id = self.customers_controller.get_id_from_index(self.customer_index)
        if customer_id <= 0:
            return
        filters = [
            AdvancedSearchDataclass(
                clause=WHERE_CLAUSE,
                column_name=ADVANCED_SEARCH_COLUMNS["customer_id"],
                query="= ?",
                value=customer_id,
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
        search_widget.advanced_search_controller.start_history_filter(filters)
