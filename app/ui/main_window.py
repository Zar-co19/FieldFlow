import os
from collections import deque

from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QFrame, QLabel, QPushButton, QStackedWidget,
    QLineEdit, QMessageBox, QSizePolicy
)
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLineEdit,
    QListWidget,
    QStackedWidget,
    QSizePolicy,
)
from app.communication.protocol_handler import ProtocolHandler
from app.runtime.device_registry import DeviceRegistry
from app.runtime.variable_registry import VariableRegistry
from app.hmi.binding_engine import VariableBindingEngine

from app.ui.pages.dashboard import DashboardPage
from app.ui.pages.devices import DevicesPage
from app.ui.pages.variables import VariablesPage
from app.ui.pages.deployment import DeploymentPage
from app.ui.pages.plc import PLCPage
from app.ui.pages.generic import GenericPage
from app.ui.hmi.builder import HMIBuilderPage


class MainWindow(QMainWindow):

    NAV = [
        ("⌂", "Dashboard"),
        ("☑", "Builder"),
        ("▣", "Devices"),
        ("⌁", "Variables"),
        ("▣", "PLC / I/O"),
        ("♧", "Alarms"),
        ("▥", "Trends"),
        ("▤", "Reports"),
        ("⬡", "Deployment"),
        ("⚙", "Settings"),
    ]

    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            "FieldFlow — Industrial Automation Platform"
        )

        self.setMinimumSize(1100, 650)
        self._set_laptop_geometry()

        # ==================================================
        # CORE SERVICES
        # ==================================================

        self.protocol = ProtocolHandler()
        self.devices = DeviceRegistry()
        self.variables = VariableRegistry()

        # HMI Variable Binding Engine
        self.hmi_binding = VariableBindingEngine(
            self.variables,
            self
        )
        # Backend logging remains active.
        # No terminal/log panel is created in the UI.
        self.event_log = deque(maxlen=500)

        # Device liveness is evaluated using monotonic time.
        # This timer runs in the Qt GUI thread and does not perform network I/O.
        self.device_timeout_timer = QTimer(self)
        self.device_timeout_timer.setInterval(1000)
        self.device_timeout_timer.timeout.connect(
            self.devices.check_timeouts
        )
        self.device_timeout_timer.start()

        self.protocol.client_connected.connect(
            self.devices.connected
        )

        self.protocol.client_disconnected.connect(
            self.devices.disconnected
        )

        self.protocol.message_received.connect(
            self.on_message
        )

        self.protocol.log.connect(
            self.add_log
        )

        self.protocol.server_state.connect(
            self.on_server_state
        )

        # ==================================================
        # CENTRAL WIDGET
        # ==================================================

        central = QWidget()
        central.setObjectName("CentralWidget")

        central.setStyleSheet("""
            QWidget#CentralWidget {
                background-color: #061426;
            }
        """)

        self.setCentralWidget(central)

        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ==================================================
        # SIDEBAR
        # ==================================================

        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(220)

        side.setStyleSheet("""
            QFrame#Sidebar {
                background-color: #06182B;
                border-right: 1px solid #123B59;
            }

            QPushButton#Nav {
                background-color: transparent;
                color: #C5D8EA;
                text-align: left;
                padding-left: 15px;
                border: none;
                border-radius: 6px;
                font-size: 13px;
                font-weight: 500;
            }

            QPushButton#Nav:hover {
                background-color: #0B2D49;
                color: #FFFFFF;
            }

            QPushButton#Nav:checked {
                background-color: #123F63;
                color: #FFFFFF;
                border-left: 4px solid #00C8F5;
                padding-left: 11px;
                font-weight: 700;
            }

            QLabel#SidebarFooter {
                color: #83A8C7;
                font-size: 12px;
            }
        """)

        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(10, 14, 10, 14)
        side_layout.setSpacing(7)

        # --------------------------------------------------
        # FIELD FLOW LOGO
        # --------------------------------------------------

        logo_path = os.path.abspath(
            os.path.join(
                os.path.dirname(__file__),
                "..",
                "assets",
                "logo",
                "fieldflow_logo.png"
            )
        )

        self.logo_label = QLabel()
        self.logo_label.setAlignment(Qt.AlignCenter)
        self.logo_label.setFixedHeight(88)
        self.logo_label.setStyleSheet("""
            background: transparent;
            border: none;
            padding: 4px;
        """)

        logo_pixmap = QPixmap(logo_path)

        if not logo_pixmap.isNull():
            self.logo_label.setPixmap(
                logo_pixmap.scaled(
                    QSize(190, 72),
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
            )
        else:
            self.logo_label.setText(
                '<span style="color:#00C8F5;'
                'font-size:21px;font-weight:800;">'
                'FIELD FLOW</span>'
            )

        side_layout.addWidget(self.logo_label)

        # Divider below logo
        logo_divider = QFrame()
        logo_divider.setFixedHeight(1)
        logo_divider.setStyleSheet(
            "background-color:#12334D;"
        )

        side_layout.addWidget(logo_divider)
        side_layout.addSpacing(12)

        # --------------------------------------------------
        # NAVIGATION
        # --------------------------------------------------

        self.nav_buttons = []

        for index, (glyph, name) in enumerate(self.NAV):

            button = QPushButton(
                f"{glyph}    {name}"
            )

            button.setObjectName("Nav")
            button.setCheckable(True)
            button.setMinimumHeight(43)
            button.setCursor(Qt.PointingHandCursor)
            button.setChecked(index == 0)

            button.clicked.connect(
                lambda checked=False, idx=index:
                self.navigate(idx)
            )

            side_layout.addWidget(button)
            self.nav_buttons.append(button)

        side_layout.addStretch(1)

        # --------------------------------------------------
        # SIDEBAR FOOTER
        # --------------------------------------------------

        footer_line = QFrame()
        footer_line.setFixedSize(48, 2)
        footer_line.setStyleSheet(
            "background-color:#087EAD;"
        )

        side_layout.addWidget(footer_line)
        side_layout.addSpacing(8)

        footer = QLabel(
            '<span style="color:#00C8F5;'
            'font-weight:700;">FIELD FLOW</span>'
            '<br>'
            '<span style="color:#83A8C7;">'
            'v0.1.0 • Prototype</span>'
        )

        footer.setObjectName("SidebarFooter")
        footer.setTextFormat(Qt.RichText)

        side_layout.addWidget(footer)

        outer.addWidget(side)

        # ==================================================
        # MAIN CONTENT
        # ==================================================

        main = QWidget()
        main.setObjectName("MainContent")

        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ==================================================
        # TOPBAR
        # ==================================================

        top = QFrame()
        top.setObjectName("Topbar")
        top.setFixedHeight(58)

        top.setStyleSheet("""
            QFrame#Topbar {
                background-color: #07192D;
                border-bottom: 1px solid #123B59;
            }

            QLineEdit {
                background-color: #06172A;
                color: #E5F2FF;
                border: 1px solid #16496B;
                border-radius: 6px;
                padding: 6px 10px;
                selection-background-color: #087EAD;
            }

            QLabel {
                background: transparent;
                color: #8EABC5;
            }

            QPushButton#Primary {
                background-color: #00BCEB;
                color: #041525;
                border: none;
                border-radius: 6px;
                padding: 7px 14px;
                font-weight: 700;
            }

            QPushButton#Primary:hover {
                background-color: #32D3FF;
            }
        """)

        top_layout = QHBoxLayout(top)
        top_layout.setContentsMargins(14, 7, 14, 7)
        top_layout.setSpacing(10)

        search = QLineEdit()
        search.setPlaceholderText(
            "⌕  Search anything...     Ctrl + K"
        )

        search.setMaximumWidth(380)
        search.setMinimumHeight(35)

        top_layout.addWidget(search)

        top_layout.addStretch(1)

        self.ip_label = QLabel(
            "PC listener 0.0.0.0"
        )

        top_layout.addWidget(self.ip_label)

        self.port = QLineEdit("5000")
        self.port.setFixedWidth(76)
        self.port.setFixedHeight(35)
        self.port.setAlignment(Qt.AlignCenter)

        top_layout.addWidget(self.port)

        self.tcp_button = QPushButton("Start TCP")
        self.tcp_button.setObjectName("Primary")
        self.tcp_button.setMinimumHeight(35)
        self.tcp_button.setMinimumWidth(90)

        self.tcp_button.clicked.connect(
            self.toggle_tcp
        )

        top_layout.addWidget(self.tcp_button)

        main_layout.addWidget(top)

        # ==================================================
        # PAGE AREA
        # ==================================================

        self.pages = QStackedWidget()
        self.pages.setObjectName("PageStack")

        self.pages.setStyleSheet("""
            QStackedWidget#PageStack {
                background-color: #061426;
                border: none;
            }
        """)

        main_layout.addWidget(self.pages, 1)

        # Dashboard
        self.dashboard = DashboardPage(self)
        self.pages.addWidget(self.dashboard)

        # Page mapping
        self.page_indices = {
            "Dashboard": 0
        }

        # Create PLC page before HMI Builder runtime is used so both can share
        # the same central PLC runtime instance.
        self.plc_page = PLCPage(self)

        # Other pages
        page_list = [
            
            (
                "Builder",
                HMIBuilderPage(self)
            ),
            
            (
                "Devices",
                DevicesPage(self)
            ),
            (
                "Variables",
                VariablesPage(self)
            ),
            (
                "PLC / I/O",
                self.plc_page
            ),
            (
                "Alarms",
                GenericPage(
                    "Alarm Management",
                    "Alarm monitoring and acknowledgement."
                )
            ),
            (
                "Trends",
                GenericPage(
                    "Trends & Historian",
                    "Historical and realtime data trends."
                )
            ),
            (
                "Reports",
                GenericPage(
                    "Reports",
                    "System reports and data exports."
                )
            ),
            (
                "Deployment",
                DeploymentPage(self)
            ),
            (
                "Settings",
                GenericPage(
                    "Settings",
                    "Connection and runtime settings."
                )
            ),
        ]

        for name, page in page_list:

            index = self.pages.addWidget(page)
            self.page_indices[name] = index

        outer.addWidget(main, 1)

        # ==================================================
        # GLOBAL STYLE
        # ==================================================

        self.setStyleSheet("""
            QMainWindow {
                background-color: #061426;
            }
        """)

        self.on_server_state(
            self.protocol.running
        )

    # ======================================================
    # LAPTOP WINDOW GEOMETRY
    # ======================================================

    def _set_laptop_geometry(self):

        screen = QApplication.primaryScreen()

        if screen is None:
            self.resize(1440, 810)
            return

        available = screen.availableGeometry()

        max_width = min(
            1700,
            int(available.width() * 0.96)
        )

        max_height = min(
            950,
            int(available.height() * 0.92)
        )

        width = max_width
        height = int(width * 9 / 16)

        if height > max_height:
            height = max_height
            width = int(height * 16 / 9)

        self.resize(width, height)

        x = available.x() + (
            available.width() - width
        ) // 2

        y = available.y() + (
            available.height() - height
        ) // 2

        self.move(x, y)

    # ======================================================
    # NAVIGATION
    # ======================================================

    def navigate(self, idx):

        if idx < 0 or idx >= self.pages.count():
            return

        self.pages.setCurrentIndex(idx)

        for index, button in enumerate(
            self.nav_buttons
        ):
            button.setChecked(index == idx)

    # ======================================================
    # TCP CONTROL
    # ======================================================

    def toggle_tcp(self):

        if self.protocol.running:
            self.protocol.stop()
            self.tcp_button.setText("Start TCP")
            return

        try:
            port = int(self.port.text())

            if not 1 <= port <= 65535:
                raise ValueError

        except ValueError:

            QMessageBox.warning(
                self,
                "Invalid port",
                "Port harus antara 1 dan 65535."
            )

            return

        self.protocol.start(port=port)

    def on_server_state(self, running):

        self.tcp_button.setText(
            "Stop TCP" if running else "Start TCP"
        )

        self.ip_label.setText(
            "PC listener 0.0.0.0"
            if running
            else "PC listener stopped"
        )

        self.add_log(
            "[SYSTEM] TCP listener " +
            ("started" if running else "stopped")
        )

    # ======================================================
    # MESSAGE HANDLING
    # ======================================================


    def on_message(self, peer, msg):

        if isinstance(msg, dict):

            # Every valid message refreshes device liveness and identity.
            # ETL payloads may not contain identity fields; DeviceRegistry
            # safely falls back to the TCP peer in that case.
            self.devices.update(peer, msg)

            kind = msg.get("type", "unknown")

            if kind == "etl_data":

                # 1. Update Variable Registry.
                changed_variables = self.variables.update_etl(
                    peer,
                    msg
                )

                # 2. Kirim perubahan ke HMI Binding Engine.
                self.hmi_binding.notify_updated(
                    changed_variables
                )

            # 3. Simpan log komunikasi.
            self.add_log(
                f"RX {peer} | {kind} | {msg}"
            )

        else:
            self.add_log(
                f"RX {peer} | {msg}"
            )

    # ======================================================
    # BACKEND LOGGING
    # ======================================================

    def add_log(self, msg):

        # Keep logs available internally.
        # Deliberately no visible terminal widget.
        self.event_log.append(str(msg))

    # ======================================================
    # SHUTDOWN
    # ======================================================

    def closeEvent(self, event):

        if hasattr(self, "device_timeout_timer"):
            self.device_timeout_timer.stop()

        self.protocol.stop()
        event.accept()