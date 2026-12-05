from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QHeaderView, QTableView

from material_register.db.models.inventory_models.inventory_history_model import (
    InventoryHistoryModel,
)
from material_register.services.error_handler import ErrorHandler
from material_register.ui.config.ui_constants import LOG_LEVEL_WARNING, LOGGER_UI
from material_register.ui.config.ui_defaults import DEFAULT_TEXTS
from material_register.ui.inventory.inventory_widgets.inventory_history_context_menu import (
    InventoryHistoryContextMenu,
)
from material_register.ui.setup.headers_texts import HeadersTexts
from material_register.ui.setup.ui_texts import UiTexts

if TYPE_CHECKING:
    from material_register.ui.inventory.inventory_widgets.inventory_history_widget import (
        InventoryHistoryWidget,
    )


class InventoryHistoryView(QTableView):
    def __init__(self, inventory_history_widget: "InventoryHistoryWidget"):
        super().__init__(inventory_history_widget)
        self.setObjectName("inventoryHistoryView")
        self.inventory_history_widget = inventory_history_widget

    def setup_ui(self) -> None:
        model = self.model()
        if not isinstance(model, InventoryHistoryModel):
            ErrorHandler.handle_error(
                f"Invalid model instance: {self.__class__.__name__}",
                LOGGER_UI,
                LOG_LEVEL_WARNING,
            )
            ErrorHandler.ui_texts_error = "UNKNOWN_ERROR"
            return
        self._setup_texts()
        self._setup_headers_texts(model)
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

    def _setup_headers_texts(self, model: InventoryHistoryModel) -> None:
        if not HeadersTexts.set_inventory_history_headers_text(self, model):
            ErrorHandler.handle_error(
                f"Headers text load failed: {self.__class__.__name__}",
                LOGGER_UI,
                LOG_LEVEL_WARNING,
            )
            ErrorHandler.ui_texts_error = "TEXTS_LOAD_FAILED"

    def _setup_behavior(self) -> None:
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.setVerticalScrollMode(QTableView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollMode(QTableView.ScrollMode.ScrollPerPixel)
        self.verticalHeader().hide()
        self.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.setSortingEnabled(False)
        self.setCornerButtonEnabled(False)
        self.setAlternatingRowColors(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

    def open_context_menu(self, position: QPoint) -> None:
        index = self.indexAt(position)
        if not index.isValid():
            return
        menu = InventoryHistoryContextMenu(self, self.inventory_history_widget)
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
