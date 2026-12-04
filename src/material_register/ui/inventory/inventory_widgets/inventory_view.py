from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QHeaderView, QTableView

from material_register.db.config.model_constants import (
    INVENTORY_COLUMNS_MAP,
    INVENTORY_VIEW_HIDDEN_COLUMNS,
)
from material_register.db.models.inventory_models.inventory_model import InventoryModel
from material_register.db.models.inventory_models.inventory_proxy_model import (
    InventoryProxyModel,
)
from material_register.services.error_handler import ErrorHandler
from material_register.ui.config.ui_constants import (
    INVENTORY_HORIZONTAL_PADDING,
    LOG_LEVEL_WARNING,
    LOGGER_UI,
)
from material_register.ui.config.ui_defaults import DEFAULT_TEXTS
from material_register.ui.inventory.inventory_widgets.inventory_context_menu import (
    InventoryContextMenu,
)
from material_register.ui.setup.headers_texts import HeadersTexts
from material_register.ui.setup.ui_texts import UiTexts

if TYPE_CHECKING:
    from material_register.ui.inventory.inventory_widget import InventoryWidget


class InventoryView(QTableView):
    def __init__(self, inventory_widget: "InventoryWidget") -> None:
        super().__init__(inventory_widget)
        self.setObjectName("inventoryView")
        self.inventory_widget = inventory_widget

    def setup_ui(self) -> None:
        model = self.model()
        if not isinstance(model, InventoryProxyModel):
            ErrorHandler.handle_error(
                f"Invalid model instance: {self.__class__.__name__}",
                LOGGER_UI,
                LOG_LEVEL_WARNING,
            )
            ErrorHandler.ui_texts_error = "UNKNOWN_ERROR"
            return
        self._setup_texts()
        self._setup_headers_texts(model)
        self._setup_columns()
        self._setup_headers(model)
        self._setup_behavior()

    def _setup_texts(self) -> None:
        self.menu_texts = UiTexts.UI_TEXTS.get(self.__class__.__name__, {})
        if self.menu_texts:
            return
        ErrorHandler.handle_error(
            f"Texts load failed: {self.__class__.__name__}",
            LOGGER_UI,
            LOG_LEVEL_WARNING,
        )
        ErrorHandler.ui_texts_error = "TEXTS_LOAD_FAILED"
        self.menu_texts = DEFAULT_TEXTS.get(self.__class__.__name__, {})

    def _setup_columns(self) -> None:
        for column_name in INVENTORY_VIEW_HIDDEN_COLUMNS:
            column_index = INVENTORY_COLUMNS_MAP.get(column_name)
            if column_index is not None:
                self.setColumnHidden(column_index, True)

    def _setup_headers(self, model: InventoryProxyModel) -> None:
        header = self.horizontalHeader()
        active_column = INVENTORY_COLUMNS_MAP["commodity_active"]
        for col in range(model.columnCount()):
            if col == active_column:
                header.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            else:
                header.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        self.resizeColumnsToContents()
        self.setColumnWidth(
            active_column,
            self.columnWidth(active_column) + INVENTORY_HORIZONTAL_PADDING,
        )

    def _setup_headers_texts(self, model: InventoryModel) -> None:
        if HeadersTexts.set_inventory_headers_text(self, model):
            return
        ErrorHandler.handle_error(
            f"Headers text load failed: {self.__class__.__name__}",
            LOGGER_UI,
            LOG_LEVEL_WARNING,
        )
        ErrorHandler.ui_texts_error = "TEXTS_LOAD_FAILED"

    def _setup_behavior(self) -> None:
        self.setVerticalScrollMode(QTableView.ScrollMode.ScrollPerPixel)
        self.verticalHeader().hide()
        self.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.setSortingEnabled(True)
        self.sortByColumn(
            INVENTORY_COLUMNS_MAP["category_name"], Qt.SortOrder.AscendingOrder
        )
        self.setCornerButtonEnabled(False)
        self.setAlternatingRowColors(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

    def open_context_menu(self, position: QPoint) -> None:
        index = self.indexAt(position)
        if not index.isValid():
            return
        index = index.siblingAtColumn(INVENTORY_COLUMNS_MAP["commodity_id"])
        menu = InventoryContextMenu(self, self.inventory_widget)
        menu.set_commodity_index(index)
        if not self.menu_texts:
            ErrorHandler.handle_error(
                f"Texts load failed: {self.__class__.__name__}",
                LOGGER_UI,
                LOG_LEVEL_WARNING,
            )
            ErrorHandler.ui_texts_error = "TEXTS_LOAD_FAILED"
        menu.set_ui_texts(self.menu_texts)
        menu.exec(self.mapToGlobal(position))
