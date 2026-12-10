
import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSplitter,
    QTabWidget,
    QFrame,
    QMessageBox,
    QFileDialog,
)

from app.ui.hmi.canvas import HMIWorkspace
from app.ui.hmi.toolbox import WidgetToolbox
from app.ui.hmi.variable_browser import VariableBrowser
from app.ui.hmi.properties import PropertiesInspector
from app.ui.hmi.runtime import FieldFlowHMIRuntime


class HMIBuilderPage(QWidget):
    """
    FieldFlow HMI Builder.

    Integrates:
    - Widget Toolbox
    - Variable Browser
    - HMI Canvas
    - Properties Inspector
    - Variable Binding Engine
    """

    def __init__(self, app):
        super().__init__()

        self.app = app

        self.current_project_path = None
        self.project_name = "Untitled Project"
        self._runtime_window = None

        self.registry = app.variables
        self.binding_engine = app.hmi_binding

        self._build_ui()
        self._connect_signals()

    # ==================================================
    # MAIN UI
    # ==================================================

    def _build_ui(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --------------------------------------------------
        # TOP TOOLBAR
        # --------------------------------------------------

        toolbar = QFrame()
        toolbar.setObjectName("BuilderToolbar")
        toolbar.setFixedHeight(48)

        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(12, 5, 12, 5)
        toolbar_layout.setSpacing(8)

        self.project_label = QLabel(
            "HMI Builder  •  Untitled Project"
        )

        self.project_label.setStyleSheet("""
            color: #E5F2FF;
            font-size: 12px;
            font-weight: 700;
        """)

        toolbar_layout.addWidget(self.project_label)
        toolbar_layout.addStretch()

        self.new_button = QPushButton("New Screen")
        self.new_button.clicked.connect(self.new_screen)

        self.open_button = QPushButton("Open")
        self.open_button.clicked.connect(self.open_project)

        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(self.save_project)

        self.run_hmi_button = QPushButton("▶ Run HMI")
        self.run_hmi_button.setStyleSheet("background-color:#087D66;color:#FFFFFF;font-weight:700;")
        self.run_hmi_button.clicked.connect(self.run_hmi)

        self.zoom_out_button = QPushButton("−")
        self.zoom_out_button.setFixedWidth(34)
        self.zoom_out_button.clicked.connect(
            self.zoom_out
        )

        self.zoom_label = QLabel("100%")
        self.zoom_label.setMinimumWidth(48)
        self.zoom_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.zoom_in_button = QPushButton("+")
        self.zoom_in_button.setFixedWidth(34)
        self.zoom_in_button.clicked.connect(
            self.zoom_in
        )

        self.fit_button = QPushButton("Fit")
        self.fit_button.clicked.connect(
            self.fit_canvas
        )

        self.actual_size_button = QPushButton("100%")
        self.actual_size_button.clicked.connect(
            self.actual_size
        )

        self.snap_button = QPushButton("Snap: ON")
        self.snap_button.setCheckable(True)
        self.snap_button.setChecked(True)
        self.snap_button.clicked.connect(
            self.toggle_snap
        )

        self.grid_button = QPushButton("Grid: ON")
        self.grid_button.setCheckable(True)
        self.grid_button.setChecked(True)
        self.grid_button.clicked.connect(
            self.toggle_grid
        )

        for button in [
            self.new_button,
            self.open_button,
            self.save_button,
            self.run_hmi_button,
            self.zoom_out_button,
            self.zoom_in_button,
            self.fit_button,
            self.actual_size_button,
            self.snap_button,
            self.grid_button,
        ]:
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            toolbar_layout.addWidget(button)

        toolbar_layout.addWidget(self.zoom_label)

        root.addWidget(toolbar)

        # --------------------------------------------------
        # MAIN EDITOR SPLITTER
        # --------------------------------------------------

        editor_splitter = QSplitter(
            Qt.Orientation.Horizontal
        )

        editor_splitter.setChildrenCollapsible(False)

        # LEFT PANEL: TOOLBOX + VARIABLES
        left_panel = QWidget()
        left_panel.setMinimumWidth(190)
        left_panel.setMaximumWidth(320)

        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        self.left_tabs = QTabWidget()
        self.left_tabs.setTabPosition(
            QTabWidget.TabPosition.North
        )

        self.toolbox = WidgetToolbox(self)

        self.variable_browser = VariableBrowser(
            self.registry,
            self,
        )

        self.left_tabs.addTab(
            self.toolbox,
            "Components"
        )

        self.left_tabs.addTab(
            self.variable_browser,
            "Variables"
        )

        left_layout.addWidget(self.left_tabs)

        editor_splitter.addWidget(left_panel)

        # CENTER PANEL: CANVAS
        center_panel = QWidget()

        center_layout = QVBoxLayout(center_panel)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)

        canvas_header = QFrame()
        canvas_header.setFixedHeight(34)

        canvas_header.setStyleSheet("""
            QFrame {
                background-color: #0A2035;
                border-bottom: 1px solid #183B56;
            }
        """)

        canvas_header_layout = QHBoxLayout(canvas_header)
        canvas_header_layout.setContentsMargins(12, 0, 12, 0)

        self.canvas_title = QLabel(
            "SCREEN 1"
        )

        self.canvas_title.setStyleSheet("""
            color: #A9C8E5;
            font-size: 10px;
            font-weight: 700;
        """)

        self.canvas_status = QLabel(
            "1920 × 1080"
        )

        self.canvas_status.setStyleSheet("""
            color: #7898B7;
            font-size: 10px;
        """)

        canvas_header_layout.addWidget(self.canvas_title)
        canvas_header_layout.addStretch()
        canvas_header_layout.addWidget(self.canvas_status)

        center_layout.addWidget(canvas_header)

        self.canvas = HMIWorkspace(
            self,
            canvas_width=1920,
            canvas_height=1080,
        )

        center_layout.addWidget(self.canvas, 1)

        editor_splitter.addWidget(center_panel)

        # RIGHT PANEL: PROPERTIES
        self.properties = PropertiesInspector(
            variable_registry=self.registry,
            binding_engine=self.binding_engine,
            parent=self,
        )

        editor_splitter.addWidget(self.properties)

        # Initial proportions.
        editor_splitter.setSizes([
            230,
            900,
            280,
        ])

        editor_splitter.setStretchFactor(0, 0)
        editor_splitter.setStretchFactor(1, 1)
        editor_splitter.setStretchFactor(2, 0)

        root.addWidget(editor_splitter, 1)

        # --------------------------------------------------
        # STATUS BAR
        # --------------------------------------------------

        status = QFrame()
        status.setFixedHeight(27)

        status.setStyleSheet("""
            QFrame {
                background-color: #081A2D;
                border-top: 1px solid #183B56;
            }
        """)

        status_layout = QHBoxLayout(status)
        status_layout.setContentsMargins(10, 2, 10, 2)

        self.status_label = QLabel(
            "Ready"
        )

        self.status_label.setStyleSheet("""
            color: #7898B7;
            font-size: 10px;
        """)

        self.widget_count_label = QLabel(
            "0 widgets"
        )

        self.widget_count_label.setStyleSheet("""
            color: #7898B7;
            font-size: 10px;
        """)

        status_layout.addWidget(self.status_label)
        status_layout.addStretch()
        status_layout.addWidget(self.widget_count_label)

        root.addWidget(status)

        # --------------------------------------------------
        # GLOBAL STYLE
        # --------------------------------------------------

        self.setStyleSheet("""
            QWidget {
                background-color: #081A2D;
                color: #DCEBFA;
                font-family: "Segoe UI";
            }

            QPushButton {
                background-color: #102D47;
                color: #DCEBFA;
                border: 1px solid #24516E;
                border-radius: 4px;
                padding: 5px 9px;
                font-size: 10px;
            }

            QPushButton:hover {
                background-color: #164668;
                border-color: #00BCEB;
            }

            QPushButton:checked {
                background-color: #125078;
                color: #FFFFFF;
                border-color: #00BCEB;
            }

            QTabWidget::pane {
                border: none;
                background-color: #081A2D;
            }

            QTabBar::tab {
                background-color: #0A2035;
                color: #8EABC5;
                padding: 8px 12px;
                font-size: 10px;
                border: none;
            }

            QTabBar::tab:selected {
                background-color: #12334D;
                color: #FFFFFF;
                border-bottom: 2px solid #00BCEB;
            }

            QSplitter::handle {
                background-color: #183B56;
                width: 2px;
            }
        """)

    # ==================================================
    # SIGNAL CONNECTIONS
    # ==================================================

    def _connect_signals(self):

        # Toolbox -> Canvas.
        self.toolbox.widget_requested.connect(
            self.add_widget
        )

        # Canvas selection -> Properties.
        self.canvas.selection_changed.connect(
            self.on_widget_selected
        )

        # Canvas widget removed -> Unbind.
        self.canvas.widget_removed.connect(
            self.on_widget_removed
        )

        # Variable Browser -> Selected widget binding.
        self.variable_browser.variable_selected.connect(
            self.bind_selected_variable
        )

        # Binding Engine -> Widget updates.
        self.binding_engine.widget_value_changed.connect(
            self.on_variable_value_changed
        )

        # Properties changes.
        self.properties.property_changed.connect(
            self.on_property_changed
        )

        # Registry update is forwarded by MainWindow.
        self.binding_engine.variable_changed.connect(
            self.on_variable_changed
        )

    # ==================================================
    # WIDGET CREATION
    # ==================================================

    def add_widget(self, widget_type):

        item = self.canvas.add_widget(
            widget_type=widget_type
        )

        self.status_label.setText(
            f"Added {item.widget_name}"
        )

        self.update_widget_count()

        return item

    # ==================================================
    # WIDGET SELECTION
    # ==================================================

    def on_widget_selected(self, item):

        self.properties.set_widget(item)

        if item is None:
            self.status_label.setText(
                "No widget selected"
            )
        else:
            self.status_label.setText(
                f"Selected: {item.widget_name}"
            )

    # ==================================================
    # VARIABLE BINDING
    # ==================================================

    def bind_selected_variable(self, variable_name):

        item = self.canvas.get_selected_widget()

        if item is None:

            self.status_label.setText(
                "Select a widget before binding a variable"
            )

            self.left_tabs.setCurrentWidget(
                self.variable_browser
            )

            return

        success = self.binding_engine.bind(
            item.widget_id,
            variable_name
        )

        if not success:

            self.status_label.setText(
                f"Binding failed: {variable_name}"
            )

            return

        item.properties["variable"] = variable_name

        self.properties.set_widget(item)

        self.status_label.setText(
            f"Bound {item.widget_name} → {variable_name}"
        )

    def on_variable_value_changed(
        self,
        widget_id,
        variable_name,
        data,
    ):

        for item in self.canvas.get_all_widgets():

            if item.widget_id != widget_id:
                continue

            if data is None:
                return

            # Simpan nilai aktual di properties widget.
            # Visual rendering akan dikembangkan pada tahap widget.
            item.properties["live_value"] = data.get(
                "value"
            )

            item.properties["quality"] = data.get(
                "quality",
                "Unknown"
            )

            item.update()

            if self.canvas.get_selected_widget() is item:
                self.properties._refresh_variable_value()

            break

    def on_variable_changed(self, variable_name, data):

        # Update Variable Browser when its tab is visible.
        if self.left_tabs.currentWidget() is self.variable_browser:
            self.variable_browser.refresh()

        # Keep the selected widget's Binding dropdown synchronized with
        # newly compiled GVL variables and ETL runtime variables.
        if self.properties.current_widget is not None:
            self.properties.refresh_variables(preserve_selection=True)

    # ==================================================
    # PROPERTY CHANGES
    # ==================================================

    def on_property_changed(self, item):

        if item is None:
            return

        item.update()

        self.status_label.setText(
            f"Updated: {item.widget_name}"
        )

    # ==================================================
    # WIDGET REMOVAL
    # ==================================================

    def on_widget_removed(self, widget_id):

        self.binding_engine.unbind(widget_id)

        self.update_widget_count()

        self.status_label.setText(
            f"Widget removed: {widget_id}"
        )

    # ==================================================
    # EDITOR CONTROLS
    # ==================================================

    def fit_canvas(self):
        """Menyesuaikan seluruh area desain ke viewport."""

        view = self.canvas.view

        view.fitInView(
            self.canvas.scene.sceneRect(),
            Qt.AspectRatioMode.KeepAspectRatio,
        )

        # Simpan skala aktual agar tombol zoom berikutnya konsisten.
        transform = view.transform()
        zoom = abs(transform.m11())

        view.zoom_factor = zoom
        self.zoom_label.setText(f"{int(zoom * 100)}%")

        self.status_label.setText("Canvas fitted to view")

    def actual_size(self):
        """Mengembalikan canvas ke skala 100%."""

        self.canvas.set_zoom(1.0)
        self.zoom_label.setText("100%")
        self.status_label.setText("Canvas zoom: 100%")

    def zoom_in(self):

        current = self.canvas.view.zoom_factor

        new_zoom = min(
            current * 1.15,
            self.canvas.view.max_zoom
        )

        self.canvas.set_zoom(new_zoom)

        self.zoom_label.setText(
            f"{int(new_zoom * 100)}%"
        )

    def zoom_out(self):

        current = self.canvas.view.zoom_factor

        new_zoom = max(
            current / 1.15,
            self.canvas.view.min_zoom
        )

        self.canvas.set_zoom(new_zoom)

        self.zoom_label.setText(
            f"{int(new_zoom * 100)}%"
        )

    def toggle_snap(self, enabled):

        self.canvas.set_snap_enabled(enabled)

        self.snap_button.setText(
            "Snap: ON" if enabled else "Snap: OFF"
        )

    def toggle_grid(self, enabled):

        self.canvas.view.grid_size = (
            20 if enabled else 0
        )

        self.canvas.scene.update()

        self.grid_button.setText(
            "Grid: ON" if enabled else "Grid: OFF"
        )


    # ==================================================
    # HMI RUNTIME
    # ==================================================

    def run_hmi(self):
        """Open the current builder layout in a separate operator window."""
        project_data = self._build_project_data()
        if not project_data.get("widgets"):
            QMessageBox.information(
                self, "HMI Runtime",
                "Tambahkan minimal satu widget sebelum menjalankan HMI.",
            )
            return

        if self._runtime_window is not None:
            try:
                self._runtime_window.close()
            except RuntimeError:
                self._runtime_window = None

        self._runtime_window = FieldFlowHMIRuntime(
            project_data, self.app, self
        )
        self._runtime_window.show()
        self._runtime_window.raise_()
        self._runtime_window.activateWindow()
        self.status_label.setText("HMI Runtime opened")

    # ==================================================
    # PROJECT MANAGEMENT
    # ==================================================

    def _build_project_data(self):
        """Membentuk data project untuk disimpan."""

        widgets = []

        for item in self.canvas.get_all_widgets():
            widget_data = item.to_dict()
            properties = widget_data.get("properties", {}).copy()
            properties.pop("live_value", None)
            properties.pop("quality", None)
            widget_data["properties"] = properties
            widgets.append(widget_data)

        return {
            "application": "FieldFlow",
            "project_version": "1.0",
            "project_name": self.project_name,
            "canvas": {
                "width": self.canvas.canvas_width,
                "height": self.canvas.canvas_height,
            },
            "widgets": widgets,
        }

    def save_project(self):
        """Menyimpan project HMI ke file JSON."""

        if self.current_project_path is None:
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "Save FieldFlow Project",
                f"{self.project_name}.json",
                "FieldFlow Project (*.json)",
            )
            if not file_path:
                return
            if not file_path.lower().endswith(".json"):
                file_path += ".json"
            self.current_project_path = file_path

        try:
            project_data = self._build_project_data()

            with open(self.current_project_path, "w", encoding="utf-8") as file:
                json.dump(
                    project_data,
                    file,
                    indent=4,
                    ensure_ascii=False,
                )

            self.project_name = Path(self.current_project_path).stem
            self.project_label.setText(
                f"HMI Builder  •  {self.project_name}"
            )
            self.status_label.setText(
                f"Project saved: {self.project_name}"
            )

        except (OSError, TypeError, ValueError) as error:
            QMessageBox.critical(
                self,
                "Save Project Failed",
                f"Unable to save project:\n{error}",
            )

    def open_project(self):
        """Membuka project HMI dari file JSON."""

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Open FieldFlow Project",
            "",
            "FieldFlow Project (*.json)",
        )
        if not file_path:
            return

        try:
            with open(file_path, "r", encoding="utf-8") as file:
                project_data = json.load(file)

            if not isinstance(project_data, dict):
                raise ValueError("Invalid project structure.")
            if project_data.get("application") != "FieldFlow":
                raise ValueError("File ini bukan project FieldFlow.")

            widgets = project_data.get("widgets", [])
            canvas_data = project_data.get("canvas", {})

            if not isinstance(widgets, list):
                raise ValueError("Data widgets harus berupa list.")
            if not isinstance(canvas_data, dict):
                raise ValueError("Konfigurasi canvas tidak valid.")

            canvas_width = int(canvas_data.get("width", 1920))
            canvas_height = int(canvas_data.get("height", 1080))

            if not (100 <= canvas_width <= 10000):
                raise ValueError("Lebar canvas tidak valid.")
            if not (100 <= canvas_height <= 10000):
                raise ValueError("Tinggi canvas tidak valid.")

            # Validasi semua widget sebelum mengubah project aktif.
            validated_widgets = []
            for index, data in enumerate(widgets):
                if not isinstance(data, dict):
                    raise ValueError(f"Widget ke-{index + 1} tidak valid.")

                position = data.get("position", {})
                size = data.get("size", {})
                properties = data.get("properties", {})

                if not isinstance(position, dict):
                    raise ValueError(f"Position widget ke-{index + 1} tidak valid.")
                if not isinstance(size, dict):
                    raise ValueError(f"Size widget ke-{index + 1} tidak valid.")
                if not isinstance(properties, dict):
                    raise ValueError(f"Properties widget ke-{index + 1} tidak valid.")

                validated_widgets.append({
                    "id": data.get("id"),
                    "type": str(data.get("type", "numeric")),
                    "name": str(data.get("name", "Widget")),
                    "x": float(position.get("x", 0)),
                    "y": float(position.get("y", 0)),
                    "width": max(20.0, float(size.get("width", 150))),
                    "height": max(20.0, float(size.get("height", 90))),
                    "properties": properties.copy(),
                })

            self.canvas.clear_canvas()
            self.canvas.canvas_width = canvas_width
            self.canvas.canvas_height = canvas_height
            self.canvas.scene.setSceneRect(
                0, 0, canvas_width, canvas_height
            )
            self.canvas_status.setText(
                f"{canvas_width} × {canvas_height}"
            )

            for data in validated_widgets:
                properties = data["properties"]
                properties.pop("live_value", None)
                properties.pop("quality", None)

                item = self.canvas.add_widget(
                    widget_type=data["type"],
                    name=data["name"],
                    x=data["x"],
                    y=data["y"],
                    width=data["width"],
                    height=data["height"],
                    properties=properties,
                )

                saved_id = data["id"]
                if isinstance(saved_id, str) and saved_id:
                    item.widget_id = saved_id

                variable_name = properties.get("variable")
                if isinstance(variable_name, str) and variable_name:
                    self.binding_engine.bind(
                        item.widget_id,
                        variable_name,
                        allow_missing=True,
                    )

                item.update()

            self.project_name = str(
                project_data.get("project_name", Path(file_path).stem)
            )
            self.current_project_path = file_path
            self.project_label.setText(
                f"HMI Builder  •  {self.project_name}"
            )

            self.update_widget_count()
            self.fit_canvas()
            self.status_label.setText(
                f"Project loaded: {self.project_name}"
            )

        except (
            OSError,
            json.JSONDecodeError,
            ValueError,
            TypeError,
            KeyError,
        ) as error:
            QMessageBox.critical(
                self,
                "Open Project Failed",
                f"Unable to open project:\n{error}",
            )

    # ==================================================
    # SCREEN MANAGEMENT
    # ==================================================

    def new_screen(self):

        answer = QMessageBox.question(
            self,
            "New Screen",
            "Remove all widgets and create a blank screen?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        self.canvas.clear_canvas()

        self.current_project_path = None
        self.project_name = "Untitled Project"
        self._runtime_window = None

        self.project_label.setText(
            "HMI Builder  •  Untitled Project"
        )

        self.canvas_title.setText(
            "SCREEN 1"
        )

        self.update_widget_count()

        self.status_label.setText(
            "New blank screen created"
        )

    # ==================================================
    # STATUS
    # ==================================================

    def update_widget_count(self):

        count = len(
            self.canvas.get_all_widgets()
        )

        self.widget_count_label.setText(
            f"{count} widgets"
        )
