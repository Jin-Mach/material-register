from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QResizeEvent, QShowEvent
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QScrollArea, QSplitter, QWidget

from material_register.controllers.settings_controllers.tools_settings_controller import (
    ToolsSettingsController,
)
from material_register.providers.settings_provider import SettingsProvider
from material_register.services.error_handler import ErrorHandler
from material_register.ui.config.ui_constants import (
    LOG_LEVEL_WARNING,
    LOGGER_UI,
    UI_SPACING,
)
from material_register.ui.dialogs.error_dialog import ErrorDialog
from material_register.ui.dialogs.settings_dialog import SettingsDialog
from material_register.ui.helpers.window_state_manager import WindowStateManager
from material_register.ui.setup.ui_texts import UiTexts
from material_register.ui.setup.ui_widgets import disable_context_menu
from material_register.ui.tools.right_toolbar_widget import RightToolbarWidget
from material_register.ui.widgets.menu_bar import MenuBar
from material_register.ui.widgets.side_panel import SidePanel
from material_register.ui.widgets.stacked_widget import StackedWidget
from material_register.ui.widgets.status_bar import StatusBar


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(900, 600)
        self.status_bar = StatusBar(self)
        self.setStatusBar(self.status_bar)
        self.setCentralWidget(self._create_ui())
        self._setup_ui()
        self._create_connection()
        self._after_init()

    def _create_ui(self) -> QWidget:
        central_widget = QWidget()
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(UI_SPACING)
        self.side_panel = SidePanel(self)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.stacked_widget = StackedWidget(self)
        self.right_toolbar_widget = RightToolbarWidget(self)
        self.scroll_area.setWidget(self.stacked_widget)
        self.splitter.addWidget(self.scroll_area)
        self.splitter.addWidget(self.right_toolbar_widget.tools_container)
        main_layout.addWidget(self.side_panel)
        main_layout.addWidget(self.splitter, 1)
        main_layout.addWidget(self.right_toolbar_widget.buttons_container)
        central_widget.setLayout(main_layout)
        return central_widget

    def _setup_ui(self) -> None:
        self._setup_texts()
        self._setup_menu_bar()
        self._setup_splitter()
        disable_context_menu(
            self.findChildren(QWidget),
            ignored_widgets=(
                "transactionsView",
                "customersView",
                "inventoryView",
                "inventoryHistoryView",
                "searchTransactionsView",
            ),
        )

    def _setup_texts(self) -> None:
        if UiTexts.set_ui_texts(self, []):
            return
        ErrorHandler.handle_error(
            f"Texts load failed: {self.__class__.__name__}",
            LOGGER_UI,
            LOG_LEVEL_WARNING,
        )
        ErrorHandler.ui_texts_error = "TEXTS_LOAD_FAILED"
        if UiTexts.set_default_texts(self, []):
            return

    def _create_connection(self) -> None:
        buttons_map = {
            self.side_panel.transactions_button: 0,
            self.side_panel.customers_button: 1,
            self.side_panel.export_button: 2,
            self.side_panel.inventory_button: 3,
            self.side_panel.catalog_button: 4,
            self.side_panel.search_button: 5,
        }
        for button, index in buttons_map.items():
            button.clicked.connect(
                lambda _, i=index: self.stacked_widget.setCurrentIndex(i)
            )
        self.side_panel.settings_button.clicked.connect(self._show_settings_dialog)
        self.splitter.splitterMoved.connect(self._update_splitter_size)

    def _setup_menu_bar(self) -> None:
        self.menu_bar = MenuBar(self)
        self.setMenuBar(self.menu_bar)

    def _setup_splitter(self) -> None:
        self.tools_width = (
            SettingsProvider.SETTINGS.get("tools", {})
            .get("right_toolbar_panel", {})
            .get("user", {})
            .get("splitterWidth", 400)
        )

    def _show_settings_dialog(self) -> None:
        self.settings_dialog = SettingsDialog(self)
        self.settings_dialog.exec()

    def _handle_startup_errors(self) -> None:
        error = ErrorHandler.ui_texts_error
        if error != "":
            ErrorDialog(self).show_dialog(error, False)
            ErrorHandler.ui_texts_error = ""

    def _update_splitter_size(self) -> None:
        self.tools_width = self.splitter.sizes()[1]

    def _after_init(self) -> None:
        self.right_toolbar_widget.database_backup_widget.database_backup_controller.start_thread()

    def _before_close(self) -> None:
        self.stacked_widget.search_widget.shut_down()
        ToolsSettingsController.save_tools(self.tools_width, self.right_toolbar_widget)
        SettingsProvider.save_settings()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.right_toolbar_widget.update_tools_max_width()

    def showEvent(self, event: QShowEvent) -> None:
        if not WindowStateManager.load_geometry(self, self.__class__.__name__):
            screen = self.screen()
            geometry = screen.availableGeometry()
            frame = self.frameGeometry()
            frame.moveCenter(geometry.center())
            self.move(frame.topLeft())
        super().showEvent(event)
        self._handle_startup_errors()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._before_close()
        WindowStateManager.save_geometry(self, self.__class__.__name__)
        super().closeEvent(event)
