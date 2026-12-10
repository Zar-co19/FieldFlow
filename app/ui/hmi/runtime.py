"""FieldFlow HMI Runtime window.

Renders a saved/in-memory HMI Builder project in an operator popup and binds
widgets to the shared VariableRegistry / central PLC runtime.
"""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QBrush, QPainter
from PySide6.QtWidgets import QGraphicsItem
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGraphicsScene, QGraphicsView, QInputDialog, QMessageBox,
)

from app.ui.hmi.canvas import HMIWidgetItem


class RuntimeHMIWidgetItem(HMIWidgetItem):
    """Non-editable runtime widget with operator interaction."""

    def __init__(self, *args, write_callback=None, value_callback=None,
                 feedback_callback=None, pulse_ms=150, **kwargs):
        super().__init__(*args, **kwargs)
        self.write_callback = write_callback
        self.value_callback = value_callback
        self.feedback_callback = feedback_callback
        # PLC scan default is 50 ms. Keep a momentary command TRUE long
        # enough to be observed by at least one scan, even on a quick click.
        self.pulse_ms = max(100, int(pulse_ms))
        self._press_generation = 0
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, False)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setAcceptHoverEvents(True)

    def _variable(self):
        return str(self.properties.get("variable", "")).strip()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.widget_type == "button":
            variable = self._variable()
            if variable and self.write_callback:
                self._press_generation += 1
                success = bool(self.write_callback(variable, True))
                self.properties["pressed"] = success
                self.update()
                if self.feedback_callback:
                    self.feedback_callback(
                        f"BUTTON DOWN · {variable} = TRUE" if success
                        else f"WRITE FAILED · {variable}"
                    )
            else:
                if self.feedback_callback:
                    self.feedback_callback("BUTTON NOT BOUND · pilih variabel GVL")
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton and self.widget_type == "switch":
            variable = self._variable()
            if variable and self.write_callback:
                current = self.value_callback(variable) if self.value_callback else False
                self.write_callback(variable, not bool(current))
            event.accept()
            return

        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.widget_type == "button":
            variable = self._variable()
            generation = self._press_generation
            if variable and self.write_callback:
                # Delay the falling edge so a fast mouse click cannot be
                # shorter than the PLC cyclic scan interval.
                if self.feedback_callback:
                    self.feedback_callback(
                        f"PULSE HOLD · {variable} · {self.pulse_ms} ms"
                    )
                QTimer.singleShot(
                    self.pulse_ms,
                    lambda v=variable, g=generation: self._finish_momentary(v, g),
                )
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _finish_momentary(self, variable, generation):
        # Ignore an old delayed release if the operator has pressed the same
        # widget again in the meantime.
        if generation != self._press_generation:
            return
        success = bool(self.write_callback and self.write_callback(variable, False))
        self.properties["pressed"] = False
        self.update()
        if self.feedback_callback:
            self.feedback_callback(
                f"BUTTON UP · {variable} = FALSE" if success
                else f"RELEASE FAILED · {variable}"
            )

    def mouseDoubleClickEvent(self, event):
        if self.widget_type in {"input", "numeric_input"}:
            variable = self._variable()
            if variable and self.value_callback and self.write_callback:
                current = self.value_callback(variable)
                minimum = float(self.properties.get("min", -100000000))
                maximum = float(self.properties.get("max", 100000000))
                unit = str(self.properties.get("unit", "")).strip()
                suffix = f" {unit}" if unit else ""

                if isinstance(current, bool):
                    self.set_runtime_feedback("INPUT BLOCKED · BOOL variable cannot use Numeric Input")
                    event.accept()
                    return
                elif (
                    (isinstance(current, int) and not isinstance(current, bool)
                     and self.properties.get("input_mode", "auto") == "auto")
                    or self.properties.get("input_mode", "auto") == "integer"
                ):
                    try:
                        initial = int(float(current if current is not None else 0))
                    except (TypeError, ValueError):
                        initial = 0
                    value, accepted = QInputDialog.getInt(
                        None, "HMI Numeric Input", f"Set {variable}{suffix}",
                        initial, int(minimum), int(maximum), 1,
                    )
                else:
                    try:
                        initial = float(current if current is not None else 0)
                    except (TypeError, ValueError):
                        initial = 0.0
                    value, accepted = QInputDialog.getDouble(
                        None, "HMI Numeric Input", f"Set {variable}{suffix}",
                        initial, minimum, maximum, int(self.properties.get("decimals", 2)),
                    )

                if accepted:
                    success = self.write_callback(variable, value)
                    if success:
                        self.properties["live_value"] = value
                        self.update()
            else:
                self.set_runtime_feedback("INPUT NOT BOUND · pilih variabel GVL")
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class FieldFlowHMIRuntime(QDialog):
    """Standalone HMI operator window."""

    def __init__(self, project_data, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.project_data = project_data or {}
        self.items = {}
        self._fullscreen = False

        project_name = self.project_data.get("project_name", "FieldFlow HMI")
        self.setWindowTitle(f"FieldFlow HMI Runtime — {project_name}")
        self.setMinimumSize(800, 480)
        self.resize(1280, 720)
        self.setStyleSheet("""
            QDialog { background:#061426; color:#DCEBFA; }
            QLabel { color:#BBD3E8; }
            QPushButton { background:#102D47; color:#E5F2FF; border:1px solid #24516E;
                          border-radius:4px; padding:6px 12px; }
            QPushButton:hover { background:#164668; border-color:#00BCEB; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        toolbar = QHBoxLayout()
        self.title_label = QLabel(str(project_name))
        self.title_label.setStyleSheet("font-weight:700;font-size:13px;color:#E5F2FF;")
        self.status_label = QLabel("HMI RUNTIME · CONNECTING")
        self.status_label.setMinimumWidth(260)
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.fullscreen_button = QPushButton("Full Screen")
        self.fullscreen_button.clicked.connect(self.toggle_fullscreen)
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.close)
        toolbar.addWidget(self.title_label)
        toolbar.addStretch(1)
        toolbar.addWidget(self.status_label)
        toolbar.addWidget(self.fullscreen_button)
        toolbar.addWidget(close_button)
        root.addLayout(toolbar)

        self.scene = QGraphicsScene(self)
        canvas = self.project_data.get("canvas", {})
        self.canvas_width = max(100, int(canvas.get("width", 1920)))
        self.canvas_height = max(100, int(canvas.get("height", 1080)))
        self.scene.setSceneRect(0, 0, self.canvas_width, self.canvas_height)
        self.scene.setBackgroundBrush(QBrush(QColor("#071729")))

        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        self.view.setBackgroundBrush(QBrush(QColor("#071729")))
        self.view.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        root.addWidget(self.view, 1)

        self._load_widgets()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(100)
        self.refresh_timer.timeout.connect(self.refresh_values)
        self.refresh_timer.start()
        self.refresh_values()
        QTimer.singleShot(0, self._fit_canvas)

    def _load_widgets(self):
        for data in self.project_data.get("widgets", []):
            if not isinstance(data, dict):
                continue
            position = data.get("position", {}) or {}
            size = data.get("size", {}) or {}
            properties = dict(data.get("properties", {}) or {})
            properties.pop("live_value", None)
            properties.pop("quality", None)

            item = RuntimeHMIWidgetItem(
                widget_type=data.get("type", "numeric"),
                name=data.get("name", "Widget"),
                width=size.get("width", 150),
                height=size.get("height", 90),
                properties=properties,
                write_callback=self.write_variable,
                value_callback=self.read_variable,
                feedback_callback=self.set_runtime_feedback,
                pulse_ms=150,
            )
            item.widget_id = str(data.get("id") or item.widget_id)
            item.setPos(float(position.get("x", 0)), float(position.get("y", 0)))
            self.scene.addItem(item)
            self.items[item.widget_id] = item

    def set_runtime_feedback(self, message):
        self.status_label.setText(str(message))

    def read_variable(self, name):
        name = str(name or "").strip()
        record = getattr(self.app.variables, "values", {}).get(name)
        if isinstance(record, dict):
            return record.get("value")

        plc_page = getattr(self.app, "plc_page", None)
        if plc_page is not None:
            runtime = getattr(plc_page, "runtime", None)
            if runtime is not None and runtime.compiler is not None:
                for row in runtime.watch_snapshot():
                    if row.get("name") == name:
                        return row.get("raw_value")
        return None

    def write_variable(self, name, value):
        plc_page = getattr(self.app, "plc_page", None)
        if plc_page is None or not hasattr(plc_page, "write_hmi_variable"):
            self.status_label.setText("WRITE BLOCKED · PLC runtime unavailable")
            return False
        success = plc_page.write_hmi_variable(name, value)
        self.status_label.setText(
            f"WRITE OK · {name}" if success else f"WRITE BLOCKED · {name} (read-only or PLC stopped)"
        )
        return success

    def refresh_values(self):
        plc_page = getattr(self.app, "plc_page", None)
        plc_running = bool(plc_page and getattr(plc_page.runtime, "running", False))
        for item in self.items.values():
            variable = str(item.properties.get("variable", "")).strip()
            if not variable:
                item.properties["live_value"] = None
                item.properties["quality"] = "Unknown"
                item.update()
                continue

            record = getattr(self.app.variables, "values", {}).get(variable)
            if isinstance(record, dict):
                item.properties["live_value"] = record.get("value")
                item.properties["quality"] = record.get("quality", "Good")
            else:
                value = self.read_variable(variable)
                item.properties["live_value"] = value
                item.properties["quality"] = "Good" if value is not None else "Unknown"
            item.update()

        if not self.status_label.text().startswith(("BUTTON", "PULSE", "WRITE", "RELEASE")):
            self.status_label.setText(
                "PLC ONLINE · HMI LIVE" if plc_running else "HMI LIVE · PLC STOPPED / SENSOR DATA ONLY"
            )

    def _fit_canvas(self):
        self.view.fitInView(
            self.scene.sceneRect(),
            Qt.AspectRatioMode.KeepAspectRatio,
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_canvas()

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self.fullscreen_button.setText("Full Screen")
        else:
            self.showFullScreen()
            self.fullscreen_button.setText("Exit Full Screen")

    def closeEvent(self, event):
        self.refresh_timer.stop()
        super().closeEvent(event)
