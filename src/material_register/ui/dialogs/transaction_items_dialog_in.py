from typing import TYPE_CHECKING

from PySide6.QtCore import QModelIndex
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from material_register.services.error_handler import ErrorHandler
from material_register.ui.config.ui_constants import (
    LOG_LEVEL_WARNING,
    LOGGER_UI,
    PAYMENT_TRANSFER,
    UI_MARGINS_5,
    UI_SPACING,
)
from material_register.ui.dialogs.message_boxes import MessageBoxes
from material_register.ui.dialogs.transaction_widgets.transaction_info_widget import (
    TransactionInfoWidget,
)
from material_register.ui.dialogs.transaction_widgets.transactions_items_widget import (
    TransactionsItemsWidget,
)
from material_register.ui.helpers.window_positioning import centre_dialog
from material_register.ui.helpers.window_state_manager import WindowStateManager
from material_register.ui.setup.ui_texts import UiTexts
from material_register.ui.setup.ui_widgets import disable_context_menu

if TYPE_CHECKING:
    from material_register.controllers.transactions_controller import (
        TransactionsController,
    )
    from material_register.db.models.transactions_models.transaction_items_model_in import (
        TransactionItemsModelIn,
    )
    from material_register.ui.transactions.transactions_widget import TransactionsWidget


# noinspection PyTypeChecker
class TransactionItemsDialogIn(QDialog):
    def __init__(
        self,
        transactions_controller: "TransactionsController",
        payment_type: str,
        create_data: dict[str, str | int],
        transactions_widget: "TransactionsWidget",
        transfer_type: str,
    ) -> None:
        super().__init__(transactions_widget)
        self.setMinimumSize(800, 500)
        self.transactions_controller = transactions_controller
        self.payment_type = payment_type
        self.create_data = create_data
        self.transactions_widget = transactions_widget
        self.transfer_type = transfer_type
        self.setLayout(self._create_ui())
        self._setup_ui()
        self.set_create_data(create_data)
        self._create_connection()

    def _create_ui(self) -> QVBoxLayout:
        main_layout = QVBoxLayout()
        main_layout.setSpacing(UI_SPACING)
        main_layout.setContentsMargins(*UI_MARGINS_5)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout()
        scroll_layout.setSpacing(UI_SPACING)
        main_layout.setContentsMargins(*UI_MARGINS_5)
        self.transaction_info_widget = TransactionInfoWidget(self, self.transfer_type)
        self.transactions_items_widget = TransactionsItemsWidget(
            self, self.transfer_type
        )
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.save_transaction_button = button_box.button(
            QDialogButtonBox.StandardButton.Ok
        )
        self.save_transaction_button.setObjectName("saveTransactionButton")
        self.cancel_transaction_button = button_box.button(
            QDialogButtonBox.StandardButton.Cancel
        )
        self.cancel_transaction_button.setObjectName("cancelTransactionButton")
        scroll_layout.addWidget(self.transaction_info_widget)
        scroll_layout.addWidget(self.transactions_items_widget, 3)
        scroll_widget.setLayout(scroll_layout)
        scroll_area.setWidget(scroll_widget)
        main_layout.addWidget(scroll_area)
        main_layout.addWidget(button_box)
        return main_layout

    def _setup_ui(self) -> None:
        self.save_transaction_button.setEnabled(False)
        self._setup_texts()
        self._setup_context_menu()

    def _setup_texts(self) -> None:
        widgets = [self.save_transaction_button, self.cancel_transaction_button]
        ui_texts = UiTexts.UI_TEXTS.get(self.__class__.__name__, {})
        self.cash_payment = ui_texts.get("CASH", "CASH")
        self.transfer_payment = ui_texts.get("TRANSFER", "TRANSFER")
        if not ui_texts:
            ErrorHandler.handle_error(
                f"Texts load failed: {self.__class__.__name__}",
                LOGGER_UI,
                LOG_LEVEL_WARNING,
            )
            ErrorHandler.ui_texts_error = "TEXTS_LOAD_FAILED"
            return
        if UiTexts.set_ui_texts(self, widgets):
            return
        ErrorHandler.handle_error(
            f"Texts load failed: {self.__class__.__name__}",
            LOGGER_UI,
            LOG_LEVEL_WARNING,
        )
        ErrorHandler.ui_texts_error = "TEXTS_LOAD_FAILED"
        if UiTexts.set_default_texts(self, widgets):
            return

    def _create_connection(self) -> None:
        self.save_transaction_button.clicked.connect(self.accept)
        self.cancel_transaction_button.clicked.connect(self.reject)
        self.transaction_info_widget.update_transaction_info_button.clicked.connect(
            self._update_create_data
        )
        self.transactions_items_widget.add_item_button.clicked.connect(
            self._add_transaction_item
        )
        self.transactions_items_widget.update_item_button.clicked.connect(
            self._update_transaction_item
        )
        self.transactions_items_widget.delete_item_button.clicked.connect(
            self._delete_transaction_item
        )

    def _setup_context_menu(self) -> None:
        disable_context_menu(self.findChildren(QWidget))

    def setup_total_value(self, model: "TransactionItemsModelIn") -> None:
        self.transactions_items_widget.setup_total_value(model)

    def _setup_create_data(self, create_data: dict[str, str | int]) -> None:
        payment_type = create_data.get("paymentType", "N/A")
        payment_text = self.cash_payment
        if payment_type == PAYMENT_TRANSFER:
            payment_text = self.transfer_payment
        self.payment_text = payment_text
        self.payment_type = payment_type
        self.is_invoiced = create_data.get("isInvoiced", False)
        self.customer_id = create_data.get("customerId", None)
        self.customer = create_data.get("customer", "")
        self.document_number = create_data.get("documentNumber", "")
        self.address = create_data.get("address", "")
        self.notes = create_data.get("notes", "")

    def set_create_data(self, create_data: dict[str, str | int]) -> None:
        self._setup_create_data(create_data)
        self.transaction_info_widget.set_create_data(
            self.payment_text,
            self.payment_type,
            self.is_invoiced,
            self.customer,
            self.document_number,
            self.address,
            self.notes,
        )

    def _update_create_data(self) -> None:
        new_data = self.transactions_controller.create_transaction_data(
            self.transfer_type, update_transaction=True
        )
        if new_data is None:
            return
        self.set_create_data(new_data)

    def _add_transaction_item(self) -> None:
        new_item_data = self.transactions_controller.create_category_commodity_data(
            self.transfer_type
        )
        if new_item_data is None:
            return
        self.transactions_items_widget.add_item(new_item_data)
        self.save_transaction_button.setFocus()

    def _update_transaction_item(self) -> None:
        index, item_data = self._get_item_data()
        if item_data:
            update_item_data = (
                self.transactions_controller.update_category_commodity_data(
                    item_data, self.transfer_type
                )
            )
            if update_item_data is None:
                return
            self.transactions_items_widget.update_item(index, update_item_data)

    def _delete_transaction_item(self) -> None:
        index, item_data = self._get_item_data()
        informative_text = ""
        if item_data:
            informative_text = f"{item_data['commodity']}\n({item_data['unitCount']}{item_data['commoditySuffix']})"
        question = MessageBoxes.show_question(
            self, "DELETE_TRANSACTION_ITEM", informative_text
        )
        if question:
            self.transactions_items_widget.delete_item(index)
            if self.transactions_items_widget.current_model.rowCount() == 0:
                self.transactions_items_widget.add_item_button.setFocus()

    def return_transaction_data(self) -> dict[str, str | int | bool]:
        return {
            "transaction_type": self.transfer_type,
            "customer_id": self.customer_id,
            "payment_type": self.payment_type,
            "is_invoiced": self.transaction_info_widget.is_invoiced(),
            "notes": self.transaction_info_widget.get_notes(),
        }

    def done(self, result: int) -> None:
        WindowStateManager.save_geometry(self, self.__class__.__name__)
        super().done(result)

    def _get_item_data(
        self,
    ) -> tuple[QModelIndex | None, dict[str, str | int | float] | None]:
        index = self.transactions_items_widget.get_selected_index()
        if index is None or not index.isValid():
            return index, None
        data = self.transactions_items_widget.transaction_item_model_in.get_transaction_item_data(
            index
        )
        return index, data

    def get_current_model(self) -> "TransactionItemsModelIn":
        return self.transactions_items_widget.current_model

    def showEvent(self, event: QShowEvent) -> None:
        if not WindowStateManager.load_geometry(self, self.__class__.__name__):
            centre_dialog(self)
        super().showEvent(event)
        self.transactions_items_widget.add_item_button.setFocus()
