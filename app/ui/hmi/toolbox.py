
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QPushButton,
    QHeaderView,
)


class WidgetToolbox(QWidget):
    """
    FieldFlow HMI Widget Toolbox.

    Menyediakan library komponen HMI berdasarkan kategori.

    Signal:
        widget_requested(str)

    Signal mengirimkan tipe widget yang dipilih.
    """

    widget_requested = Signal(str)

    COMPONENTS = {
        "Instrumentation": [
            ("Gauge", "gauge"),
            ("Trend", "trend"),
            ("Indicator", "indicator"),
            ("Pilot Lamp", "pilot_lamp"),
            ("Numeric", "numeric"),
            ("Bar", "bar"),
            ("Transmitter", "transmitter"),
        ],

        "Piping": [
            ("Tank", "tank"),
            ("Valve", "valve"),
            ("Pipe", "pipe"),
            ("Pump", "pump"),
            ("Motor", "motor"),
            ("Conveyor", "conveyor"),
        ],

        "Control": [
            ("Switch", "switch"),
            ("Button", "button"),
            ("Input", "input"),
            ("Numeric Input", "numeric_input"),
        ],

        "Visualization": [
            ("Label", "label"),
            ("Chart", "chart"),
            ("Image", "image"),
        ],
    }

    def __init__(self, parent=None):
        super().__init__(parent)

        self._build_ui()
        self.populate_components()

    # ==================================================
    # USER INTERFACE
    # ==================================================

    def _build_ui(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        # Header.
        header = QHBoxLayout()

        title = QLabel("COMPONENTS")
        title.setStyleSheet("""
            color: #E3F2FF;
            font-size: 12px;
            font-weight: 700;
        """)

        header.addWidget(title)
        header.addStretch()

        root.addLayout(header)

        # Search.
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search components..."
        )

        self.search_input.setClearButtonEnabled(True)

        self.search_input.textChanged.connect(
            self.filter_components
        )

        root.addWidget(self.search_input)

        # Component tree.
        self.tree = QTreeWidget()

        self.tree.setColumnCount(1)
        self.tree.setHeaderHidden(True)

        self.tree.setRootIsDecorated(True)
        self.tree.setItemsExpandable(True)
        self.tree.setIndentation(15)

        self.tree.setAnimated(True)
        self.tree.setUniformRowHeights(True)

        self.tree.setSelectionMode(
            QTreeWidget.SelectionMode.SingleSelection
        )

        self.tree.setStyleSheet("""
            QTreeWidget {
                background-color: #071729;
                color: #D7E9F7;
                border: none;
                outline: none;
                font-size: 11px;
            }

            QTreeWidget::item {
                min-height: 30px;
                padding: 3px;
                border-radius: 4px;
            }

            QTreeWidget::item:hover {
                background-color: #10334E;
            }

            QTreeWidget::item:selected {
                background-color: #125078;
                color: #FFFFFF;
            }

            QTreeWidget::branch {
                background-color: transparent;
            }
        """)

        self.tree.itemDoubleClicked.connect(
            self._on_item_double_clicked
        )

        root.addWidget(self.tree, 1)

        # Footer.
        footer = QLabel(
            "Double-click a component to add it to canvas"
        )

        footer.setWordWrap(True)

        footer.setStyleSheet("""
            color: #7898B7;
            font-size: 10px;
        """)

        root.addWidget(footer)

        self.setMinimumWidth(190)

        self.setStyleSheet("""
            QWidget {
                background-color: #081A2D;
            }

            QLineEdit {
                background-color: #061426;
                color: #E5F2FF;
                border: 1px solid #1B4562;
                border-radius: 5px;
                padding: 7px;
                font-size: 11px;
            }

            QLineEdit:focus {
                border: 1px solid #00BCEB;
            }
        """)

    # ==================================================
    # COMPONENT POPULATION
    # ==================================================

    def populate_components(self):

        self.tree.clear()

        for category, components in self.COMPONENTS.items():

            category_item = QTreeWidgetItem([
                category
            ])

            category_item.setData(
                0,
                Qt.ItemDataRole.UserRole,
                None
            )

            category_item.setFlags(
                category_item.flags()
                & ~Qt.ItemFlag.ItemIsSelectable
            )

            category_item.setExpanded(True)

            for display_name, widget_type in components:

                item = QTreeWidgetItem([
                    f"   ◇   {display_name}"
                ])

                item.setData(
                    0,
                    Qt.ItemDataRole.UserRole,
                    widget_type
                )

                item.setToolTip(
                    0,
                    f"Add {display_name} widget to HMI Canvas"
                )

                category_item.addChild(item)

            self.tree.addTopLevelItem(category_item)

    # ==================================================
    # SEARCH FILTER
    # ==================================================

    def filter_components(self, keyword):

        keyword = keyword.strip().lower()

        for index in range(
            self.tree.topLevelItemCount()
        ):

            category = self.tree.topLevelItem(index)

            category_name = category.text(0).lower()

            category_matches = (
                keyword in category_name
            )

            visible_children = 0

            for child_index in range(
                category.childCount()
            ):

                child = category.child(child_index)

                widget_type = child.data(
                    0,
                    Qt.ItemDataRole.UserRole
                )

                display_name = child.text(0).lower()

                matches = (
                    not keyword
                    or category_matches
                    or keyword in display_name
                    or keyword in str(widget_type).lower()
                )

                child.setHidden(not matches)

                if matches:
                    visible_children += 1

            category.setHidden(
                visible_children == 0
            )

            if keyword and visible_children:
                category.setExpanded(True)

            elif not keyword:
                category.setExpanded(True)

    # ==================================================
    # COMPONENT SELECTION
    # ==================================================

    def _on_item_double_clicked(
        self,
        item,
        column
    ):

        widget_type = item.data(
            0,
            Qt.ItemDataRole.UserRole
        )

        # Abaikan item kategori.
        if not widget_type:
            return

        self.widget_requested.emit(
            str(widget_type)
        )

    # ==================================================
    # PUBLIC API
    # ==================================================

    def get_components(self):
        """
        Mengambil daftar seluruh komponen.
        """

        return self.COMPONENTS.copy()

    def reset_search(self):

        self.search_input.clear()

    def set_components(self, components):
        """
        Mengganti library komponen.

        Format:
            {
                "Category": [
                    ("Display Name", "widget_type")
                ]
            }
        """

        self.COMPONENTS = components
        self.populate_components()
        self.reset_search()
