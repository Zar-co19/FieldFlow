
from PySide6.QtCore import Qt, Signal, QSignalBlocker
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QDoubleSpinBox,
    QFormLayout,
    QTabWidget,
    QScrollArea,
    QFrame,
    QPushButton,
    QColorDialog,
)


class PropertiesInspector(QWidget):
    """
    FieldFlow HMI Properties Inspector.

    Mengatur properti widget yang dipilih pada Canvas.

    Mendukung:
    - General properties
    - Variable binding
    - Display configuration
    """

    property_changed = Signal(object)

    def __init__(
        self,
        variable_registry=None,
        binding_engine=None,
        parent=None,
    ):
        super().__init__(parent)

        self.registry = variable_registry
        self.binding_engine = binding_engine

        self.current_widget = None
        self._loading = False

        self._build_ui()

    # ==================================================
    # USER INTERFACE
    # ==================================================

    def _build_ui(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.tabs = QTabWidget()

        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: none;
                background: #081A2D;
            }

            QTabBar::tab {
                background: #0A2035;
                color: #8EABC5;
                padding: 10px 18px;
                border-bottom: 2px solid transparent;
                font-size: 11px;
            }

            QTabBar::tab:selected {
                color: #FFFFFF;
                background: #102C45;
                border-bottom: 2px solid #00C8F5;
            }
        """)

        self.general_tab = QWidget()
        self.binding_tab = QWidget()
        self.display_tab = QWidget()

        self._build_general_tab()
        self._build_binding_tab()
        self._build_display_tab()

        self.tabs.addTab(self.general_tab, "Properties")
        self.tabs.addTab(self.binding_tab, "Binding")
        self.tabs.addTab(self.display_tab, "Display")

        root.addWidget(self.tabs)

        self.setMinimumWidth(245)

        self.setStyleSheet("""
            PropertiesInspector {
                background-color: #081A2D;
            }

            QLabel {
                color: #B7CDE0;
                font-size: 11px;
                background: transparent;
            }

            QLineEdit,
            QComboBox,
            QSpinBox,
            QDoubleSpinBox {
                background-color: #061729;
                color: #E5F2FF;
                border: 1px solid #1B4562;
                border-radius: 4px;
                padding: 6px;
                min-height: 22px;
                font-size: 11px;
            }

            QLineEdit:focus,
            QComboBox:focus,
            QSpinBox:focus,
            QDoubleSpinBox:focus {
                border: 1px solid #00BCEB;
            }

            QComboBox QAbstractItemView {
                background-color: #0B2035;
                color: #E5F2FF;
                selection-background-color: #125078;
            }

            QPushButton {
                background-color: #102D47;
                color: #DCEBFA;
                border: 1px solid #24516E;
                border-radius: 4px;
                padding: 6px;
            }

            QPushButton:hover {
                background-color: #164668;
            }
        """)

    # ==================================================
    # GENERAL TAB
    # ==================================================

    def _build_general_tab(self):

        root = QVBoxLayout(self.general_tab)
        root.setContentsMargins(12, 14, 12, 12)
        root.setSpacing(12)

        self.general_status = QLabel(
            "Select a widget to edit its properties."
        )

        self.general_status.setWordWrap(True)
        self.general_status.setStyleSheet(
            "color: #7898B7;"
        )

        root.addWidget(self.general_status)

        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(
            Qt.AlignmentFlag.AlignLeft
        )

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Widget name")
        self.name_input.editingFinished.connect(
            self._update_name
        )

        self.type_input = QLineEdit()
        self.type_input.setReadOnly(True)

        self.x_input = self._create_integer_input()
        self.y_input = self._create_integer_input()

        self.width_input = self._create_integer_input(
            minimum=20,
            maximum=5000,
        )

        self.height_input = self._create_integer_input(
            minimum=20,
            maximum=5000,
        )

        self.x_input.valueChanged.connect(self._update_position)
        self.y_input.valueChanged.connect(self._update_position)

        self.width_input.valueChanged.connect(
            self._update_size
        )

        self.height_input.valueChanged.connect(
            self._update_size
        )

        form.addRow("Name", self.name_input)
        form.addRow("Type", self.type_input)
        form.addRow("Position X", self.x_input)
        form.addRow("Position Y", self.y_input)
        form.addRow("Width", self.width_input)
        form.addRow("Height", self.height_input)

        root.addLayout(form)
        root.addStretch()

    # ==================================================
    # BINDING TAB
    # ==================================================

    def _build_binding_tab(self):

        root = QVBoxLayout(self.binding_tab)
        root.setContentsMargins(12, 14, 12, 12)
        root.setSpacing(12)

        title = QLabel("VARIABLE BINDING")
        title.setStyleSheet("""
            color: #00C8F5;
            font-weight: 700;
            font-size: 11px;
        """)

        root.addWidget(title)

        description = QLabel(
            "Select a runtime variable to connect "
            "with this HMI widget."
        )

        description.setWordWrap(True)
        description.setStyleSheet(
            "color: #7898B7;"
        )

        root.addWidget(description)

        form = QFormLayout()
        form.setSpacing(12)

        self.variable_combo = QComboBox()
        self.variable_combo.setEditable(False)
        self.variable_combo.addItem(
            "Select variable...",
            None
        )

        self.variable_combo.currentIndexChanged.connect(
            self._update_binding
        )

        self.variable_value = QLabel("--")
        self.variable_value.setStyleSheet("""
            color: #00C8F5;
            font-size: 18px;
            font-weight: 700;
        """)

        self.variable_quality = QLabel("--")
        self.variable_quality.setStyleSheet(
            "color: #7898B7;"
        )

        self.unit_input = QLineEdit()
        self.unit_input.setPlaceholderText("e.g. V, %, °C")

        self.unit_input.editingFinished.connect(
            self._update_display_properties
        )

        form.addRow("Variable", self.variable_combo)
        form.addRow("Current Value", self.variable_value)
        form.addRow("Quality", self.variable_quality)
        form.addRow("Unit", self.unit_input)

        root.addLayout(form)

        self.refresh_variables_button = QPushButton(
            "Refresh Variables"
        )

        self.refresh_variables_button.clicked.connect(
            self.refresh_variables
        )

        root.addWidget(self.refresh_variables_button)

        self.clear_binding_button = QPushButton(
            "Clear Binding"
        )

        self.clear_binding_button.clicked.connect(
            self.clear_binding
        )

        root.addWidget(self.clear_binding_button)

        root.addStretch()

    # ==================================================
    # DISPLAY TAB
    # ==================================================

    def _build_display_tab(self):

        root = QVBoxLayout(self.display_tab)
        root.setContentsMargins(12, 14, 12, 12)
        root.setSpacing(12)

        title = QLabel("DISPLAY CONFIGURATION")
        title.setStyleSheet("""
            color: #00C8F5;
            font-weight: 700;
        """)

        root.addWidget(title)

        form = QFormLayout()
        form.setSpacing(12)

        self.minimum_input = QDoubleSpinBox()
        self.minimum_input.setRange(-1000000, 1000000)
        self.minimum_input.setDecimals(3)
        self.minimum_input.valueChanged.connect(
            self._update_display_properties
        )

        self.maximum_input = QDoubleSpinBox()
        self.maximum_input.setRange(-1000000, 1000000)
        self.maximum_input.setDecimals(3)
        self.maximum_input.setValue(100)
        self.maximum_input.valueChanged.connect(
            self._update_display_properties
        )

        self.fill_color = "#00AEEF"

        self.color_button = QPushButton(
            "Choose Fill Color"
        )

        self.color_button.clicked.connect(
            self._choose_color
        )

        self.on_color_input = QLineEdit("#20D68A")
        self.on_color_input.setPlaceholderText("#20D68A")
        self.off_color_input = QLineEdit("#647789")
        self.off_color_input.setPlaceholderText("#647789")
        self.on_color_input.editingFinished.connect(self._update_display_properties)
        self.off_color_input.editingFinished.connect(self._update_display_properties)

        self.show_value_combo = QComboBox()
        self.show_value_combo.addItems(["True", "False"])
        self.show_value_combo.currentIndexChanged.connect(
            self._update_display_properties
        )

        self.show_unit_combo = QComboBox()
        self.show_unit_combo.addItems(["True", "False"])
        self.show_unit_combo.currentIndexChanged.connect(
            self._update_display_properties
        )

        form.addRow("Minimum", self.minimum_input)
        form.addRow("Maximum", self.maximum_input)
        form.addRow("Fill Color", self.color_button)
        form.addRow("Pilot Lamp ON", self.on_color_input)
        form.addRow("Pilot Lamp OFF", self.off_color_input)
        form.addRow("Show Value", self.show_value_combo)
        form.addRow("Show Unit", self.show_unit_combo)

        root.addLayout(form)
        root.addStretch()

    # ==================================================
    # INPUT HELPERS
    # ==================================================

    def _create_integer_input(
        self,
        minimum=-10000,
        maximum=10000,
    ):

        control = QSpinBox()
        control.setRange(minimum, maximum)

        return control

    def _set_control_value(self, control, value):

        blocker = QSignalBlocker(control)

        if isinstance(control, QComboBox):
            index = control.findData(value)

            if index >= 0:
                control.setCurrentIndex(index)

        else:
            control.setValue(value)

        del blocker

    # ==================================================
    # WIDGET SELECTION
    # ==================================================

    def set_widget(self, item):

        self.current_widget = item
        self._loading = True

        if item is None:

            self.general_status.setText(
                "Select a widget to edit its properties."
            )

            self.name_input.clear()
            self.type_input.clear()

            for control in [
                self.x_input,
                self.y_input,
                self.width_input,
                self.height_input,
            ]:
                control.setValue(0)

            self.variable_value.setText("--")
            self.variable_quality.setText("--")

            self._loading = False
            return

        self.general_status.setText(
            "Editing selected HMI widget."
        )

        self.name_input.setText(item.widget_name)
        self.type_input.setText(item.widget_type)

        self.x_input.setValue(round(item.pos().x()))
        self.y_input.setValue(round(item.pos().y()))

        self.width_input.setValue(
            round(item.widget_width)
        )

        self.height_input.setValue(
            round(item.widget_height)
        )

        properties = item.properties

        self.unit_input.setText(
            str(properties.get("unit", ""))
        )

        self.minimum_input.setValue(
            float(properties.get("min", 0))
        )

        self.maximum_input.setValue(
            float(properties.get("max", 100))
        )

        self.fill_color = properties.get(
            "fill_color",
            "#00AEEF"
        )
        self.on_color_input.setText(str(properties.get("on_color", "#20D68A")))
        self.off_color_input.setText(str(properties.get("off_color", "#647789")))

        self.color_button.setStyleSheet(
            f"background-color: {self.fill_color};"
            "color: white; padding: 7px;"
        )

        self.show_value_combo.setCurrentIndex(
            0 if properties.get("show_value", True) else 1
        )

        self.show_unit_combo.setCurrentIndex(
            0 if properties.get("show_unit", True) else 1
        )

        self.refresh_variables(
            preserve_selection=True
        )

        self._loading = False

    # ==================================================
    # VARIABLE MANAGEMENT
    # ==================================================

    def refresh_variables(self, preserve_selection=False):

        current_variable = None

        if preserve_selection and self.current_widget:
            current_variable = self.current_widget.properties.get(
                "variable"
            )

        self.variable_combo.blockSignals(True)

        self.variable_combo.clear()
        self.variable_combo.addItem(
            "Select variable...",
            None
        )

        if self.registry is not None:

            variables = getattr(
                self.registry,
                "values",
                {}
            )

            for name in sorted(variables.keys()):
                record = variables.get(name, {})
                scope = str(record.get("scope", "")).upper() if isinstance(record, dict) else ""
                display_name = f"[GVL] {name}" if scope == "GVL" else name

                self.variable_combo.addItem(
                    display_name,
                    name
                )

        if current_variable:
            index = self.variable_combo.findData(
                current_variable
            )

            if index >= 0:
                self.variable_combo.setCurrentIndex(index)

        self.variable_combo.blockSignals(False)

        self._refresh_variable_value()

    def _update_binding(self, index):

        if self._loading or self.current_widget is None:
            return

        variable_name = self.variable_combo.currentData()

        widget_id = self.current_widget.widget_id

        if variable_name is None:

            self.clear_binding()
            return

        if self.binding_engine is not None:

            success = self.binding_engine.bind(
                widget_id,
                variable_name
            )

            if not success:

                self.variable_combo.blockSignals(True)
                self.variable_combo.setCurrentIndex(0)
                self.variable_combo.blockSignals(False)

                self.variable_value.setText(
                    "Variable unavailable"
                )

                return

        self.current_widget.properties["variable"] = (
            variable_name
        )

        self._refresh_variable_value()
        self.property_changed.emit(self.current_widget)

    def _refresh_variable_value(self):

        if self.current_widget is None:
            return

        variable_name = self.current_widget.properties.get(
            "variable"
        )

        if not variable_name or self.registry is None:
            self.variable_value.setText("--")
            self.variable_quality.setText("--")
            return

        data = self.registry.values.get(variable_name)

        if not isinstance(data, dict):

            self.variable_value.setText("Unavailable")
            self.variable_quality.setText("Unknown")
            return

        value = data.get("value", "--")
        quality = data.get("quality", "Unknown")

        self.variable_value.setText(str(value))
        self.variable_quality.setText(str(quality))

    def clear_binding(self):

        if self.current_widget is None:
            return

        widget_id = self.current_widget.widget_id

        if self.binding_engine is not None:
            self.binding_engine.unbind(widget_id)

        self.current_widget.properties.pop(
            "variable",
            None
        )

        self.variable_combo.blockSignals(True)
        self.variable_combo.setCurrentIndex(0)
        self.variable_combo.blockSignals(False)

        self.variable_value.setText("--")
        self.variable_quality.setText("--")

        self.property_changed.emit(self.current_widget)

    # ==================================================
    # GENERAL PROPERTY UPDATES
    # ==================================================

    def _update_name(self):

        if self._loading or self.current_widget is None:
            return

        name = self.name_input.text().strip()

        if not name:
            return

        self.current_widget.set_widget_name(name)

        self.property_changed.emit(self.current_widget)

    def _update_position(self, *_):

        if self._loading or self.current_widget is None:
            return

        self.current_widget.setPos(
            self.x_input.value(),
            self.y_input.value()
        )

        self.property_changed.emit(self.current_widget)

    def _update_size(self, *_):

        if self._loading or self.current_widget is None:
            return

        item = self.current_widget

        item.prepareGeometryChange()

        item.widget_width = self.width_input.value()
        item.widget_height = self.height_input.value()

        item.update()

        self.property_changed.emit(item)

    # ==================================================
    # DISPLAY PROPERTY UPDATES
    # ==================================================

    def _update_display_properties(self, *_):

        if self._loading or self.current_widget is None:
            return

        properties = self.current_widget.properties

        minimum = self.minimum_input.value()
        maximum = self.maximum_input.value()

        if maximum <= minimum:
            return

        properties["unit"] = self.unit_input.text()
        properties["min"] = minimum
        properties["max"] = maximum
        properties["fill_color"] = self.fill_color
        on_color = self.on_color_input.text().strip()
        off_color = self.off_color_input.text().strip()
        if QColor(on_color).isValid():
            properties["on_color"] = QColor(on_color).name()
        if QColor(off_color).isValid():
            properties["off_color"] = QColor(off_color).name()

        properties["show_value"] = (
            self.show_value_combo.currentText() == "True"
        )

        properties["show_unit"] = (
            self.show_unit_combo.currentText() == "True"
        )

        self.current_widget.update()

        self.property_changed.emit(self.current_widget)

    def _choose_color(self):

        color = QColorDialog.getColor(
            QColor(self.fill_color),
            self,
            "Select Widget Fill Color"
        )

        if not color.isValid():
            return

        self.fill_color = color.name()

        self.color_button.setStyleSheet(
            f"background-color: {self.fill_color};"
            "color: white; padding: 7px;"
        )

        self._update_display_properties()
