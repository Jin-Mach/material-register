from typing import TYPE_CHECKING

from PySide6.QtCore import QModelIndex
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from material_register.db.models.transactions_models.transaction_items_model_in import (
    TransactionItemsModelIn,
)
from material_register.db.models.transactions_models.transaction_items_model_out import (
    TransactionItemsModelOut,
)
from material_register.services.error_handler import ErrorHandler
from material_register.ui.config.styles_constants import PRICE_STYLE
from material_register.ui.config.ui_constants import (
    LOG_LEVEL_WARNING,
    LOGGER_UI,
    TRANSFER_IN,
    TRANSFER_OUT,
    UI_MARGINS_5,
    UI_SPACING,
)
from material_register.ui.dialogs.message_boxes import MessageBoxes
from material_register.ui.dialogs.transaction_widgets.transaction_view import (
    TransactionView,
)
from material_register.ui.setup.ui_texts import UiTexts

if TYPE_CHECKING:
    from material_register.ui.dialogs.transaction_items_dialog_in import (
        TransactionItemsDialogIn,
    )
    from material_register.ui.dialogs.transaction_items_dialog_out import (
        TransactionItemsDialogOut,
    )


class TransactionsItemsWidget(QWidget):
    def __init__(
        self,
        transaction_items_dialog: "TransactionItemsDialogIn | TransactionItemsDialogOut",
        transfer_type: str,
    ) -> None:
        super().__init__(transaction_items_dialog)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.transaction_items_dialog = transaction_items_dialog
        self.transfer_type = transfer_type
        self.setLayout(self._create_ui())
        self._setup_ui()

    def _create_ui(self) -> QVBoxLayout:
        main_layout = QVBoxLayout()
        main_layout.setSpacing(UI_SPACING)
        main_layout.setContentsMargins(*UI_MARGINS_5)
        self.transactions_items_view = TransactionView(self)
        self.transactions_items_view.setObjectName("transactionsItemsView")
        group_box = QGroupBox()
        info_layout = QHBoxLayout()
        info_layout.setSpacing(UI_SPACING)
        info_layout.setContentsMargins(*UI_MARGINS_5)
        self.total_count_label = QLabel()
        self.total_count_label.setObjectName("totalCountLabel")
        self.total_count_value_label = QLabel()
        self.total_count_value_label.setObjectName("totalCountValueLabel")
        self.total_price_label = QLabel()
        self.total_price_label.setObjectName("totalPriceLabel")
        self.total_price_value_label = QLabel()
        self.total_price_value_label.setObjectName("totalPriceValueLabel")
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(UI_SPACING)
        buttons_layout.setContentsMargins(*UI_MARGINS_5)
        self.add_item_button = QPushButton()
        self.add_item_button.setObjectName("addItemButton")
        self.update_item_button = QPushButton()
        self.update_item_button.setObjectName("updateItemButton")
        self.delete_item_button = QPushButton()
        self.delete_item_button.setObjectName("deleteButton")
        info_layout.addWidget(self.total_count_label)
        info_layout.addWidget(self.total_count_value_label)
        info_layout.addStretch()
        info_layout.addWidget(self.total_price_label)
        info_layout.addWidget(self.total_price_value_label)
        buttons_layout.addWidget(self.add_item_button)
        buttons_layout.addWidget(self.update_item_button)
        buttons_layout.addWidget(self.delete_item_button)
        buttons_layout.addStretch()
        group_box.setLayout(info_layout)
        main_layout.addWidget(self.transactions_items_view)
        main_layout.addWidget(group_box)
        main_layout.addLayout(buttons_layout)
        return main_layout

    def _setup_ui(self) -> None:
        disabled_buttons = [self.update_item_button, self.delete_item_button]
        for button in disabled_buttons:
            button.setEnabled(False)
        self._setup_texts()
        self._setup_style()
        self._setup_model(self.transfer_type)
        self.transactions_items_view.setup_ui()
        self._create_connection()

    def _setup_texts(self) -> None:
        widgets = [
            self.add_item_button,
            self.update_item_button,
            self.delete_item_button,
            self.total_count_label,
            self.total_price_label,
        ]
        ui_texts = UiTexts.UI_TEXTS.get(self.__class__.__name__, {})
        self.price_suffix = ui_texts.get("priceSuffix", "")
        if UiTexts.set_ui_texts(self, widgets):
            return
        ErrorHandler.handle_error(
            f"Texts load failed: {self.__class__.__name__}",
            LOGGER_UI,
            LOG_LEVEL_WARNING,
        )
        ErrorHandler.ui_texts_error = "TEXTS_LOAD_FAILED"
        UiTexts.set_default_texts(self, widgets)

    def _create_connection(self) -> None:
        selection_model = self.transactions_items_view.selectionModel()
        if selection_model:
            selection_model.selectionChanged.connect(self._update_buttons_state)
        self.current_model.rowsInserted.connect(self._update_save_button_state)
        self.current_model.rowsRemoved.connect(self._update_save_button_state)
        self.current_model.modelReset.connect(self._update_save_button_state)

    def _setup_style(self) -> None:
        font = QFont()
        font.setBold(True)
        self.total_price_value_label.setStyleSheet(PRICE_STYLE)
        self.total_price_value_label.setFont(font)

    def setup_total_value(
        self, current_model: TransactionItemsModelIn | TransactionItemsModelOut
    ) -> None:
        self.total_count_value_label.setText(str(current_model.rowCount()))
        self.total_price_value_label.setText(current_model.return_total())

    def _setup_model(self, transfer_type: str) -> None:
        if transfer_type == TRANSFER_IN:
            self.transaction_item_model_in = TransactionItemsModelIn(self.price_suffix)
            self.transactions_items_view.setModel(self.transaction_item_model_in)
            self.current_model = self.transaction_item_model_in
        elif transfer_type == TRANSFER_OUT:
            self.transaction_item_model_out = TransactionItemsModelOut()
            self.transactions_items_view.setModel(self.transaction_item_model_out)
            self.current_model = self.transaction_item_model_out

    def _check_selection(self) -> bool:
        return self.transactions_items_view.selectionModel().hasSelection()

    def _update_buttons_state(self) -> None:
        state = self._check_selection()
        self.update_item_button.setEnabled(state)
        self.delete_item_button.setEnabled(state)

    def _update_save_button_state(self) -> None:
        state = self.current_model.rowCount() > 0
        self.transaction_items_dialog.save_transaction_button.setEnabled(state)

    def add_item(self, new_item_data: dict[str, str | int | float] | None) -> None:
        if new_item_data is None:
            MessageBoxes.show_error(self, "ITEMS_DATA_FAILED", "WARNING")
            return
        self.current_model.add_item(new_item_data)
        self.setup_total_value(self.current_model)

    def update_item(
        self, index: QModelIndex, item_data: dict[str, str | int | float]
    ) -> None:
        if not item_data:
            MessageBoxes.show_error(self, "ITEMS_DATA_FAILED", "WARNING")
            return
        row = index.row()
        self.current_model.update_item(row, item_data)
        self.setup_total_value(self.current_model)

    def delete_item(self, index: QModelIndex) -> None:
        self.current_model.delete_item(index)
        self.setup_total_value(self.current_model)

    def get_selected_index(self) -> QModelIndex | None:
        index = self.transactions_items_view.selectionModel().currentIndex()
        if not index.isValid():
            return None
        return index
