
from collections import defaultdict

from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QHeaderView,
)


class VariableBrowser(QWidget):
    """
    FieldFlow HMI Variable Browser.

    Menampilkan variabel dari VariableRegistry,
    dikelompokkan berdasarkan instance sensor.

    Signal:
        variable_selected(str)
    """

    variable_selected = Signal(str)

    def __init__(self, variable_registry, parent=None):
        super().__init__(parent)

        self.registry = variable_registry
        self.selected_variable = None

        self._build_ui()

        # Refresh tampilan secara berkala.
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()

        self.refresh()

    # ==================================================
    # USER INTERFACE
    # ==================================================

    def _build_ui(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # Header.
        header = QHBoxLayout()

        title = QLabel("VARIABLE BROWSER")
        title.setStyleSheet("""
            font-size: 12px;
            font-weight: 700;
            color: #00C8F5;
        """)

        header.addWidget(title)
        header.addStretch()

        self.count_label = QLabel("0 variables")
        self.count_label.setStyleSheet(
            "color: #83A8C7; font-size: 10px;"
        )

        header.addWidget(self.count_label)
        root.addLayout(header)

        # Search.
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search variable or instance..."
        )
        self.search_input.textChanged.connect(
            self.apply_filter
        )

        root.addWidget(self.search_input)

        # Variable tree.
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)

        self.tree.setHeaderLabels([
            "Variable",
            "Value",
            "Quality",
        ])

        self.tree.setRootIsDecorated(True)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(
            QTreeWidget.SelectionMode.SingleSelection
        )

        self.tree.setStyleSheet("""
            QTreeWidget {
                background-color: #071729;
                color: #D8E8F5;
                border: 1px solid #183B56;
                border-radius: 5px;
                outline: none;
            }

            QTreeWidget::item {
                padding: 5px;
                border-bottom: 1px solid #102B42;
            }

            QTreeWidget::item:selected {
                background-color: #12466A;
                color: #FFFFFF;
            }

            QTreeWidget::item:hover {
                background-color: #0D304B;
            }

            QHeaderView::section {
                background-color: #102A42;
                color: #9EC2DC;
                border: none;
                padding: 6px;
                font-weight: 600;
            }
        """)

        self.tree.header().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )

        self.tree.header().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )

        self.tree.header().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )

        self.tree.currentItemChanged.connect(
            self._on_selection_changed
        )

        self.tree.itemDoubleClicked.connect(
            self._on_item_double_clicked
        )

        root.addWidget(self.tree, 1)

        # Footer.
        footer = QHBoxLayout()

        self.status_label = QLabel(
            "Waiting for runtime variables..."
        )
        self.status_label.setStyleSheet(
            "color: #7898B7; font-size: 10px;"
        )

        footer.addWidget(self.status_label)
        footer.addStretch()

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.refresh)

        footer.addWidget(self.refresh_button)

        root.addLayout(footer)

    # ==================================================
    # DATA
    # ==================================================

    def refresh(self):

        variables = getattr(
            self.registry,
            "values",
            {}
        )

        if not isinstance(variables, dict):
            variables = {}

        previous_selection = self.selected_variable

        grouped = defaultdict(list)

        for name, data in variables.items():

            if not isinstance(data, dict):
                continue

            instance = str(
                data.get("instance_id", "Unknown")
            )

            grouped[instance].append((name, data))

        self.tree.blockSignals(True)
        self.tree.clear()

        variable_count = 0
        selected_item = None

        for instance in sorted(grouped.keys()):

            entries = sorted(
                grouped[instance],
                key=lambda entry: entry[0].lower()
            )

            group_item = QTreeWidgetItem([
                instance,
                "",
                ""
            ])

            group_item.setData(
                0,
                Qt.ItemDataRole.UserRole,
                None
            )

            group_item.setExpanded(True)

            for name, data in entries:

                value = data.get("value", "--")
                quality = data.get("quality", "Unknown")

                variable_item = QTreeWidgetItem([
                    name,
                    str(value),
                    str(quality)
                ])

                variable_item.setData(
                    0,
                    Qt.ItemDataRole.UserRole,
                    name
                )

                variable_item.setToolTip(
                    0,
                    f"Variable: {name}\n"
                    f"Sensor: {data.get('sensor_type', '-')}\n"
                    f"Source: {data.get('source', '-')}\n"
                    f"Timestamp: {data.get('timestamp', '-')}"
                )

                group_item.addChild(variable_item)

                if name == previous_selection:
                    selected_item = variable_item

                variable_count += 1

            self.tree.addTopLevelItem(group_item)

        self.tree.blockSignals(False)

        self.count_label.setText(
            f"{variable_count} variables"
        )

        self.status_label.setText(
            "Runtime connected" if variable_count
            else "Waiting for runtime variables..."
        )

        if selected_item is not None:
            self.tree.setCurrentItem(selected_item)
        else:
            self.selected_variable = None

        self.apply_filter()

    # ==================================================
    # SEARCH
    # ==================================================

    def apply_filter(self, *_):

        keyword = self.search_input.text().strip().lower()

        for index in range(self.tree.topLevelItemCount()):

            group = self.tree.topLevelItem(index)

            group_matches = keyword in group.text(0).lower()
            visible_children = 0

            for child_index in range(group.childCount()):

                child = group.child(child_index)

                variable_name = child.text(0).lower()
                variable_value = child.text(1).lower()

                matches = (
                    not keyword
                    or group_matches
                    or keyword in variable_name
                    or keyword in variable_value
                )

                child.setHidden(not matches)

                if matches:
                    visible_children += 1

            group.setHidden(
                visible_children == 0
            )

            if keyword and visible_children:
                group.setExpanded(True)

    # ==================================================
    # SELECTION
    # ==================================================

    def _on_selection_changed(
        self,
        current,
        previous
    ):

        if current is None:
            return

        variable_name = current.data(
            0,
            Qt.ItemDataRole.UserRole
        )

        # Parent instance bukan variabel.
        if not variable_name:
            self.selected_variable = None
            return

        self.selected_variable = str(variable_name)

        self.variable_selected.emit(
            self.selected_variable
        )

    def _on_item_double_clicked(
        self,
        item,
        column
    ):

        variable_name = item.data(
            0,
            Qt.ItemDataRole.UserRole
        )

        if variable_name:
            self.selected_variable = str(variable_name)

            self.variable_selected.emit(
                self.selected_variable
            )

    # ==================================================
    # PUBLIC API
    # ==================================================

    def get_selected_variable(self):
        return self.selected_variable

    def set_registry(self, variable_registry):
        self.registry = variable_registry
        self.refresh()
