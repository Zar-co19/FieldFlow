
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap, QPainter, QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QFrame, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QSizePolicy
)


ASSET_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "assets")
)

HERO_IMAGE = os.path.join(
    ASSET_DIR, "images", "dashboard_hero.png"
)


class HeroFrame(QFrame):
    """Hero banner with a scaled industrial background."""

    def __init__(self):
        super().__init__()
        self.setObjectName("DashboardHero")
        self.pixmap = QPixmap(HERO_IMAGE)

        self.setMinimumHeight(360)
        self.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Expanding
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        rect = self.rect()

        if not self.pixmap.isNull():
            scaled = self.pixmap.scaled(
                rect.size(),
                Qt.KeepAspectRatioByExpanding,
                Qt.SmoothTransformation
            )

            x = (scaled.width() - rect.width()) // 2
            y = (scaled.height() - rect.height()) // 2

            painter.drawPixmap(
                rect,
                scaled,
                scaled.rect().adjusted(
                    x, y,
                    -x if x else 0,
                    -y if y else 0
                )
            )
        else:
            painter.fillRect(
                rect,
                QColor("#092744")
            )

        # Dark overlay for readable text
        painter.fillRect(
            rect,
            QColor(2, 15, 31, 125)
        )

        painter.end()

        super().paintEvent(event)


class DashboardPage(QWidget):

    def __init__(self, app_window):
        super().__init__()

        self.app = app_window

        self.setObjectName("DashboardPage")

        self.setStyleSheet("""
                           
            QWidget#DashboardPage QLabel {
                background-color: transparent;
                background: transparent;
                border: none;
                padding: 0px;
                margin: 0px;
            }
            QWidget#DashboardPage {
                background: #061426;
            }

            QFrame#DashboardHero {
                border: 1px solid #12618B;
                border-radius: 10px;
                background: #092744;
            }

            QFrame#ShortcutCard {
                background: rgba(3, 20, 39, 235);
                border: 1px solid #087EAD;
                border-radius: 9px;
            }

            QFrame#ShortcutCard:hover {
                border: 1px solid #00C8FF;
                background: #0A2B48;
            }

            QFrame#DashboardPanel {
                background: #081D33;
                border: 1px solid #12476A;
                border-radius: 8px;
            }

            QFrame#MetricCard {
                background: #07182B;
                border: 1px solid #145276;
                border-radius: 7px;
            }

            QLabel#Welcome {
                color: #00C8FF;
                font-size: 18px;
                font-weight: 600;
            }

            QLabel#MainTitle {
                color: #FFFFFF;
                font-size: 48px;
                font-weight: 900;
                letter-spacing: 1px;
            }

            QLabel#Tagline {
                color: #E0F0FF;
                font-size: 17px;
            }

            QLabel#IndustrialTag {
                color: #D4E9FA;
                font-size: 14px;
                letter-spacing: 2px;
                border-left: 4px solid #00C8FF;
                padding-left: 12px;
            }

            QLabel#ShortcutIcon {
                color: #00C8FF;
                font-size: 28px;
            }

            QLabel#ShortcutTitle {
                color: #F3F9FF;
                font-size: 16px;
                font-weight: 700;
            }

            QLabel#ShortcutDescription {
                color: #A9C4DC;
                font-size: 12px;
            }

            QLabel#PanelTitle {
                color: #F2F8FF;
                font-size: 15px;
                font-weight: 700;
            }

            QLabel#MutedText {
                color: #89A9C5;
                font-size: 11px;
            }

            QLabel#MetricValue {
                color: #FFFFFF;
                font-size: 29px;
                font-weight: 800;
            }

            QLabel#MetricName {
                color: #AFC8DF;
                font-size: 12px;
            }

            QLabel#StatusGood {
                color: #00D68F;
                font-size: 12px;
                font-weight: 600;
            }

            QLabel#StatusBad {
                color: #FF6677;
                font-size: 12px;
                font-weight: 600;
            }

            QPushButton#ShortcutButton {
                background: #082B47;
                color: #00C8FF;
                border: 1px solid #087EAD;
                border-radius: 5px;
                padding: 6px 13px;
                font-weight: 600;
            }

            QPushButton#ShortcutButton:hover {
                background: #07517A;
                color: white;
            }

            QTableWidget {
                background: #07182B;
                alternate-background-color: #0A223A;
                color: #DCEAF7;
                gridline-color: #153B57;
                border: none;
                selection-background-color: #075B91;
            }

            QHeaderView::section {
                background: #0A2945;
                color: #91B6D2;
                padding: 9px 7px;
                border: none;
                font-weight: 600;
            }
        """)

        self.build_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)

        self.refresh()

    def make_label(self, text, object_name=None):
        label = QLabel(text)

        if object_name:
            label.setObjectName(object_name)

        return label

    def build_ui(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 18)
        root.setSpacing(20)

        # ==================================================
        # HERO SECTION
        # ==================================================

        self.hero = HeroFrame()

        hero_layout = QVBoxLayout(self.hero)
        hero_layout.setContentsMargins(34, 28, 34, 40)
        hero_layout.setSpacing(16)

        # Welcome header
        heading = QHBoxLayout()

        welcome = self.make_label(
            "━━━━  Welcome to",
            "Welcome"
        )

        heading.addWidget(welcome)
        heading.addStretch()

        industrial = self.make_label(
            "INDUSTRIAL\nAUTOMATION\nMADE SIMPLE",
            "IndustrialTag"
        )

        heading.addWidget(
            industrial,
            0,
            Qt.AlignTop | Qt.AlignRight
        )

        hero_layout.addLayout(heading)

        # Main title
        hero_layout.addWidget(
            self.make_label(
                "FIELD FLOW",
                "MainTitle"
            )
        )

        hero_layout.addWidget(
            self.make_label(
                "Bridging Devices. Enabling Possibilities.",
                "Tagline"
            )
        )

        hero_layout.addStretch(1)

        # Shortcut cards
        shortcut_layout = QHBoxLayout()
        shortcut_layout.setSpacing(18)

        shortcuts = [
            (
                "▣",
                "Build HMI",
                "Visual editor with drag & drop components",
                1
            ),
            (
                "⌘",
                "Monitor Devices",
                "Real-time data from connected devices",
                2
            ),
            (
                "▤",
                "Manage Variables",
                "Unified runtime variables",
                3
            ),
            (
                "♧",
                "View Alarms",
                "Alarm management workspace",
                4
            )
        ]

        for icon, title, description, page_index in shortcuts:

            card = QFrame()
            card.setObjectName("ShortcutCard")
            card.setMinimumHeight(112)

            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(15, 12, 15, 11)
            card_layout.setSpacing(6)

            top = QHBoxLayout()

            top.addWidget(
                self.make_label(icon, "ShortcutIcon")
            )

            top.addWidget(
                self.make_label(title, "ShortcutTitle")
            )

            top.addStretch()

            card_layout.addLayout(top)

            card_layout.addWidget(
                self.make_label(
                    description,
                    "ShortcutDescription"
                )
            )

            bottom = QHBoxLayout()
            bottom.addStretch()

            button = QPushButton("Open  ›")
            button.setObjectName("ShortcutButton")
            button.clicked.connect(
                lambda checked=False, idx=page_index:
                self.app.navigate(idx)
            )

            bottom.addWidget(button)
            card_layout.addLayout(bottom)

            shortcut_layout.addWidget(card, 1)

        hero_layout.addLayout(shortcut_layout)

        root.addWidget(self.hero, 55)

        # ==================================================
        # BOTTOM SECTION
        # ==================================================

        bottom = QHBoxLayout()
        bottom.setSpacing(14)

        # --------------------------------------------------
        # RECENT ACTIVITY
        # --------------------------------------------------

        activity_panel = QFrame()
        activity_panel.setObjectName("DashboardPanel")

        activity_layout = QVBoxLayout(activity_panel)
        activity_layout.setContentsMargins(15, 13, 15, 13)
        activity_layout.setSpacing(10)

        activity_header = QHBoxLayout()

        activity_header.addWidget(
            self.make_label(
                "▣  Recent Activity",
                "PanelTitle"
            )
        )

        activity_header.addStretch()

        activity_header.addWidget(
            self.make_label(
                "Live runtime updates",
                "MutedText"
            )
        )

        activity_layout.addLayout(activity_header)

        self.activity_table = QTableWidget(0, 4)

        self.activity_table.setHorizontalHeaderLabels([
            "Variable",
            "Value",
            "Source",
            "Updated"
        ])

        self.activity_table.verticalHeader().setVisible(False)

        self.activity_table.setEditTriggers(
            QTableWidget.NoEditTriggers
        )

        self.activity_table.setSelectionBehavior(
            QTableWidget.SelectRows
        )

        self.activity_table.setAlternatingRowColors(True)

        self.activity_table.setShowGrid(True)

        header = self.activity_table.horizontalHeader()

        header.setSectionResizeMode(
            0, QHeaderView.Stretch
        )

        header.setSectionResizeMode(
            1, QHeaderView.ResizeToContents
        )

        header.setSectionResizeMode(
            2, QHeaderView.ResizeToContents
        )

        header.setSectionResizeMode(
            3, QHeaderView.ResizeToContents
        )

        activity_layout.addWidget(
            self.activity_table,
            1
        )

        bottom.addWidget(activity_panel, 11)

        # --------------------------------------------------
        # SYSTEM OVERVIEW
        # --------------------------------------------------

        overview_panel = QFrame()
        overview_panel.setObjectName("DashboardPanel")

        overview_layout = QVBoxLayout(overview_panel)
        overview_layout.setContentsMargins(15, 13, 15, 13)
        overview_layout.setSpacing(11)

        overview_header = QHBoxLayout()

        overview_header.addWidget(
            self.make_label(
                "▥  System Overview",
                "PanelTitle"
            )
        )

        overview_header.addStretch()

        overview_header.addWidget(
            self.make_label(
                "Live status",
                "MutedText"
            )
        )

        overview_layout.addLayout(overview_header)

        metric_grid = QGridLayout()
        metric_grid.setSpacing(10)

        self.metric_online = self.create_metric(
            "Online Devices", "0"
        )

        self.metric_known = self.create_metric(
            "Known Devices", "0"
        )

        self.metric_variables = self.create_metric(
            "Runtime Variables", "0"
        )

        self.metric_tcp = self.create_metric(
            "TCP Listener", "STOPPED"
        )

        metric_grid.addWidget(
            self.metric_online, 0, 0
        )

        metric_grid.addWidget(
            self.metric_known, 0, 1
        )

        metric_grid.addWidget(
            self.metric_variables, 1, 0
        )

        metric_grid.addWidget(
            self.metric_tcp, 1, 1
        )

        overview_layout.addLayout(metric_grid)

        # Edge server status
        status_box = QFrame()
        status_box.setObjectName("MetricCard")

        status_layout = QVBoxLayout(status_box)
        status_layout.setContentsMargins(12, 10, 12, 10)
        status_layout.setSpacing(5)

        status_layout.addWidget(
            self.make_label(
                "EDGE SERVER",
                "MutedText"
            )
        )

        self.edge_status = self.make_label(
            "● Waiting for TCP connection",
            "StatusBad"
        )

        status_layout.addWidget(self.edge_status)

        self.edge_detail = self.make_label(
            "FieldFlow Desktop Runtime v0.1",
            "MutedText"
        )

        status_layout.addWidget(self.edge_detail)

        overview_layout.addWidget(status_box)

        bottom.addWidget(overview_panel, 9)

        root.addLayout(bottom, 45)

    def create_metric(self, title, value):

        card = QFrame()
        card.setObjectName("MetricCard")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(9, 10, 9, 10)
        layout.setSpacing(5)

        name = self.make_label(
            title,
            "MetricName"
        )

        name.setAlignment(Qt.AlignCenter)

        value_label = self.make_label(
            value,
            "MetricValue"
        )

        value_label.setAlignment(Qt.AlignCenter)

        layout.addWidget(name)
        layout.addWidget(value_label)

        card.value_label = value_label

        return card

    def refresh(self):

        # ==================================================
        # DEVICE METRICS
        # ==================================================

        devices = self.app.devices.devices

        known_count = len(devices)

        online_count = sum(
            1 for device in devices.values()
            if device.status == "Online"
        )

        variable_count = len(
            self.app.variables.values
        )

        self.metric_online.value_label.setText(
            str(online_count)
        )

        self.metric_known.value_label.setText(
            str(known_count)
        )

        self.metric_variables.value_label.setText(
            str(variable_count)
        )

        # ==================================================
        # TCP STATUS
        # ==================================================

        running = self.app.protocol.running

        self.metric_tcp.value_label.setText(
            "RUNNING" if running else "STOPPED"
        )

        self.metric_tcp.value_label.setStyleSheet(
            "color:#00D68F;" if running
            else "color:#8CA9C4;"
        )

        if running:
            self.edge_status.setText(
                "● TCP Listener Running"
            )

            self.edge_status.setObjectName(
                "StatusGood"
            )

            self.edge_detail.setText(
                "Listening on port " +
                self.app.port.text()
            )

        else:
            self.edge_status.setText(
                "● TCP Listener Stopped"
            )

            self.edge_status.setObjectName(
                "StatusBad"
            )

            self.edge_detail.setText(
                "Start TCP to receive device data"
            )

        # ==================================================
        # RECENT ACTIVITY
        # ==================================================

        values = list(
            self.app.variables.values.values()
        )

        values.sort(
            key=lambda item: item.get("timestamp", ""),
            reverse=True
        )

        values = values[:8]

        self.activity_table.setRowCount(
            len(values)
        )

        for row, item in enumerate(values):

            data = [
                item.get("name", "-"),
                str(item.get("value", "-")),
                item.get("source", "-"),
                item.get("timestamp", "-")
            ]

            for col, value in enumerate(data):

                cell = QTableWidgetItem(value)

                if col == 1:
                    cell.setTextAlignment(
                        Qt.AlignCenter
                    )

                self.activity_table.setItem(
                    row, col, cell
                )

        self.activity_table.resizeRowsToContents()
