"""FieldFlow Deployment Builder.

Dynamic sensor/resource/parameter configuration driven by app.drivers.catalog.
Keeps the existing ProtocolHandler API: connected_peers() and send_json().
"""

import json
import uuid

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox,
    QSpinBox, QDoubleSpinBox, QPushButton, QTableWidget,
    QTableWidgetItem, QMessageBox, QTextEdit, QLabel, QDialog,
    QDialogButtonBox, QLineEdit, QCheckBox, QHeaderView,
    QAbstractItemView,
)

from app.ui.components.common import make_panel
from app.drivers.catalog import (
    get_driver, get_resources, get_parameters, supported_sensor_types,
)
from app.manifest.manifest_model import (
    make_sensor_manifest, validate_sensor_manifest,
)


class ResourceConfigDialog(QDialog):
    """Configure all named hardware resources for one sensor instance."""

    def __init__(self, sensor_type, current_values=None, parent=None):
        super().__init__(parent)
        self.sensor_type = sensor_type
        self.current_values = dict(current_values or {})
        self.resource_values = {}

        definition = get_driver(sensor_type) or {}
        resources = get_resources(sensor_type)

        self.setWindowTitle(f"Configure Resources — {definition.get('display_name', sensor_type)}")
        self.setMinimumWidth(420)

        root = QVBoxLayout(self)
        description = definition.get("description", "")
        if description:
            label = QLabel(description)
            label.setWordWrap(True)
            label.setStyleSheet("color: #8fa8bd;")
            root.addWidget(label)

        form = QFormLayout()
        self.inputs = {}

        if not resources:
            form.addRow(QLabel("Sensor ini menggunakan shared bus atau tidak memerlukan pin resource individual."))
        else:
            for resource in resources:
                name = str(resource.get("name", "")).strip()
                if not name:
                    continue
                label = str(resource.get("label", name))
                options = list(resource.get("port_options", []))
                combo = QComboBox()
                combo.addItems(options)
                current = self.current_values.get(name, "")
                if current:
                    index = combo.findText(str(current))
                    if index >= 0:
                        combo.setCurrentIndex(index)
                if not options:
                    combo.setEnabled(False)
                    combo.addItem("Shared bus")
                if not resource.get("required", True):
                    combo.setCurrentIndex(0 if combo.count() else -1)
                self.inputs[name] = (combo, resource)
                required_text = "" if resource.get("required", True) else " (optional)"
                form.addRow(f"{label}{required_text}", combo)

        root.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def accept(self):
        values = {}
        for name, (combo, resource) in self.inputs.items():
            value = combo.currentText().strip()
            if resource.get("required", True) and not value:
                QMessageBox.warning(self, "Resource required", f"Resource {name} wajib dikonfigurasi.")
                return
            if value and value != "Shared bus":
                values[name] = value
        self.resource_values = values
        super().accept()


class ParameterConfigDialog(QDialog):
    """Build parameter controls from catalog metadata."""

    def __init__(self, sensor_type, current_values=None, parent=None):
        super().__init__(parent)
        self.sensor_type = sensor_type
        self.current_values = dict(current_values or {})
        self.parameter_values = {}

        definition = get_driver(sensor_type) or {}
        parameters = get_parameters(sensor_type)
        self.setWindowTitle(f"Configure Parameters — {definition.get('display_name', sensor_type)}")
        self.setMinimumWidth(420)

        root = QVBoxLayout(self)
        form = QFormLayout()
        self.inputs = {}

        if not parameters:
            form.addRow(QLabel("Sensor ini tidak memiliki parameter konfigurasi tambahan."))
        else:
            for parameter in parameters:
                name = str(parameter.get("name", "")).strip()
                if not name:
                    continue
                label = str(parameter.get("label", name))
                data_type = str(parameter.get("type", "string")).lower()
                default = parameter.get("default")
                value = self.current_values.get(name, default)
                minimum = parameter.get("min")
                maximum = parameter.get("max")
                unit = str(parameter.get("unit", "")).strip()
                description = str(parameter.get("description", "")).strip()

                if data_type in ("integer", "int"):
                    widget = QSpinBox()
                    widget.setRange(
                        int(minimum) if minimum is not None else -2147483647,
                        int(maximum) if maximum is not None else 2147483647,
                    )
                    if value is not None:
                        widget.setValue(int(value))
                elif data_type in ("float", "number"):
                    widget = QDoubleSpinBox()
                    widget.setDecimals(4)
                    widget.setRange(
                        float(minimum) if minimum is not None else -1e9,
                        float(maximum) if maximum is not None else 1e9,
                    )
                    if value is not None:
                        widget.setValue(float(value))
                elif data_type in ("boolean", "bool"):
                    widget = QCheckBox()
                    widget.setChecked(bool(value))
                else:
                    widget = QLineEdit("" if value is None else str(value))

                if description:
                    widget.setToolTip(description)
                display_label = f"{label} ({unit})" if unit else label
                form.addRow(display_label, widget)
                self.inputs[name] = (widget, data_type)

        root.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def accept(self):
        values = {}
        for name, (widget, data_type) in self.inputs.items():
            if isinstance(widget, QSpinBox):
                values[name] = widget.value()
            elif isinstance(widget, QDoubleSpinBox):
                values[name] = widget.value()
            elif isinstance(widget, QCheckBox):
                values[name] = widget.isChecked()
            else:
                values[name] = widget.text().strip()
        self.parameter_values = values
        super().accept()


class DeploymentPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self._row_configs = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(10)

        panel, layout = make_panel(
            "Deployment",
            "Configure sensor resources and parameters from the driver catalog, then deploy a runtime manifest."
        )
        root.addWidget(panel)

        form = QFormLayout()
        self.slave_id = QComboBox()
        self.slave_id.setMinimumWidth(180)
        self.version = QSpinBox()
        self.version.setRange(1, 65535)
        self.version.setValue(1)

        form.addRow("Target Slave ID", self.slave_id)
        form.addRow("Manifest version", self.version)
        layout.addLayout(form)

        self.rows = QTableWidget(0, 5)
        self.rows.setHorizontalHeaderLabels([
            "Instance ID", "Sensor Type", "Interface",
            "Resources", "Parameters",
        ])
        self.rows.setAlternatingRowColors(True)
        self.rows.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.rows.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.rows.verticalHeader().setVisible(False)
        self.rows.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.rows.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.rows.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.rows.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.rows.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.rows)

        controls = QHBoxLayout()
        for label, callback, primary in [
            ("+ Add Instance", self.add_row, False),
            ("Remove Selected", self.remove_row, False),
            ("Validate", self.validate, False),
            ("Send Sensor Manifest", self.send_manifest, True),
        ]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            if primary:
                button.setObjectName("Primary")
            controls.addWidget(button)
        layout.addLayout(controls)

        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setMaximumHeight(190)
        self.preview.setPlaceholderText("Manifest preview / validation result")
        layout.addWidget(self.preview)

        self.add_row("sensor_1", "MQ_ANALOG")
        self.add_row("temp_1", "DHT11")

        self.app.protocol.client_connected.connect(lambda _: self.refresh_slaves())
        self.app.protocol.client_disconnected.connect(lambda _: self.refresh_slaves())
        self.app.protocol.message_received.connect(lambda *_: self.refresh_slaves())
        self.refresh_slaves()

    def _config_key(self, row):
        item = self.rows.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _resource_summary(self, row):
        key = self._config_key(row)
        config = self._row_configs.get(key, {})
        resources = config.get("resources", {})
        if not resources:
            sensor = self.rows.cellWidget(row, 1).currentText()
            return "Shared bus / no pin resources" if get_driver(sensor) else "Not configured"
        return " | ".join(f"{name}: {port}" for name, port in resources.items())

    def _parameter_summary(self, row):
        key = self._config_key(row)
        config = self._row_configs.get(key, {})
        params = config.get("parameters", {})
        if not params:
            return "Default / none"
        return " | ".join(f"{name}: {value}" for name, value in params.items())

    def _refresh_row_buttons(self, row):
        if row < 0 or row >= self.rows.rowCount():
            return
        resource_button = QPushButton("Configure")
        resource_button.clicked.connect(lambda _, r=row: self.configure_resources(r))
        self.rows.setCellWidget(row, 3, resource_button)

        parameter_button = QPushButton("Configure")
        parameter_button.clicked.connect(lambda _, r=row: self.configure_parameters(r))
        self.rows.setCellWidget(row, 4, parameter_button)

        key = self._config_key(row)
        config = self._row_configs.get(key, {})
        resource_button.setToolTip(self._resource_summary(row))
        parameter_button.setToolTip(self._parameter_summary(row))

        resource_count = len(get_resources(self.rows.cellWidget(row, 1).currentText()))
        resource_button.setText(f"Configure ({resource_count})" if resource_count else "Bus / N/A")
        parameter_count = len(get_parameters(self.rows.cellWidget(row, 1).currentText()))
        parameter_button.setText(f"Parameters ({parameter_count})" if parameter_count else "Defaults / N/A")

    def add_row(self, instance="", sensor="MQ_ANALOG", port=""):
        row = self.rows.rowCount()
        self.rows.insertRow(row)

        instance_item = QTableWidgetItem(instance or f"sensor_{row + 1}")
        config_key = str(uuid.uuid4())
        instance_item.setData(Qt.ItemDataRole.UserRole, config_key)
        self.rows.setItem(row, 0, instance_item)

        sensor_combo = QComboBox()
        sensor_combo.addItems(supported_sensor_types())
        if sensor_combo.findText(sensor) >= 0:
            sensor_combo.setCurrentText(sensor)
        self.rows.setCellWidget(row, 1, sensor_combo)

        definition = get_driver(sensor_combo.currentText()) or {}
        interface_label = QLineEdit(str(definition.get("interface", "DIGITAL")))
        interface_label.setReadOnly(True)
        interface_label.setFrame(False)
        self.rows.setCellWidget(row, 2, interface_label)

        self._row_configs[config_key] = {
            "resources": {},
            "parameters": {},
        }

        sensor_combo.currentTextChanged.connect(
            lambda value, r=row: self._sensor_changed(r, value)
        )

        if port:
            resources = get_resources(sensor_combo.currentText())
            if len(resources) == 1:
                self._row_configs[config_key]["resources"][resources[0]["name"]] = port

        self._refresh_row_buttons(row)

    def _sensor_changed(self, row, sensor_type):
        if row >= self.rows.rowCount():
            return
        definition = get_driver(sensor_type) or {}
        interface_widget = self.rows.cellWidget(row, 2)
        if interface_widget:
            interface_widget.setText(str(definition.get("interface", "DIGITAL")))

        key = self._config_key(row)
        if key:
            self._row_configs[key] = {"resources": {}, "parameters": {}}
        self._refresh_row_buttons(row)

    def configure_resources(self, row):
        if row < 0 or row >= self.rows.rowCount():
            return
        sensor_type = self.rows.cellWidget(row, 1).currentText()
        key = self._config_key(row)
        current = self._row_configs.get(key, {}).get("resources", {})
        dialog = ResourceConfigDialog(sensor_type, current, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._row_configs[key]["resources"] = dialog.resource_values
            self._refresh_row_buttons(row)
            self.preview.setPlainText(
                f"Resources configured for {self.rows.item(row, 0).text()}:\n" +
                self._resource_summary(row)
            )

    def configure_parameters(self, row):
        if row < 0 or row >= self.rows.rowCount():
            return
        sensor_type = self.rows.cellWidget(row, 1).currentText()
        key = self._config_key(row)
        current = self._row_configs.get(key, {}).get("parameters", {})
        dialog = ParameterConfigDialog(sensor_type, current, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._row_configs[key]["parameters"] = dialog.parameter_values
            self._refresh_row_buttons(row)
            self.preview.setPlainText(
                f"Parameters configured for {self.rows.item(row, 0).text()}:\n" +
                self._parameter_summary(row)
            )

    def remove_row(self):
        row = self.rows.currentRow()
        if row < 0:
            return
        key = self._config_key(row)
        if key:
            self._row_configs.pop(key, None)
        self.rows.removeRow(row)

    def refresh_slaves(self):
        old = self.slave_id.currentData()
        self.slave_id.clear()
        devices = sorted(
            (d for d in self.app.devices.all_devices()
             if d.status == "Online" and d.slave_id not in ("Unknown", "-")),
            key=lambda d: int(d.slave_id) if d.slave_id.isdigit() else 9999,
        )
        for device in devices:
            value = int(device.slave_id) if device.slave_id.isdigit() else device.slave_id
            self.slave_id.addItem(f"Slave ID {device.slave_id}", value)
        if old is not None:
            index = self.slave_id.findData(old)
            if index >= 0:
                self.slave_id.setCurrentIndex(index)

    def _target_slave_id(self):
        value = self.slave_id.currentData()
        if value is None:
            raise ValueError("Tidak ada Slave ID online yang dipilih.")
        return int(value)

    def build(self):
        instances = []
        for row in range(self.rows.rowCount()):
            item = self.rows.item(row, 0)
            instance_id = item.text().strip() if item else ""
            sensor_type = self.rows.cellWidget(row, 1).currentText()
            definition = get_driver(sensor_type) or {}
            interface = str(definition.get("interface", "DIGITAL")).upper()
            key = self._config_key(row)
            row_config = self._row_configs.get(key, {})
            resources = dict(row_config.get("resources", {}))

            # A single-resource sensor also exposes its selected resource as
            # the legacy primary port. The manifest model creates the canonical
            # named resources object from this mapping.
            primary_port = ""
            if resources:
                primary_port = next(iter(resources.values()))
            elif interface in ("I2C", "UART", "RS485"):
                primary_port = interface
            elif interface == "ANALOG":
                primary_port = "AI1"
            elif interface == "DIGITAL":
                primary_port = "NIO1"

            instances.append({
                "instance_id": instance_id,
                "sensor_type": sensor_type,
                "interface": interface,
                "port": primary_port,
                "resources": resources,
                "parameters": dict(row_config.get("parameters", {})),
            })

        return make_sensor_manifest(
            self._target_slave_id(),
            self.version.value(),
            instances,
        )

    def validate(self):
        try:
            message = self.build()
            errors = validate_sensor_manifest(message)
        except (TypeError, ValueError, KeyError) as exc:
            self.preview.setPlainText(f"MANIFEST BUILD ERROR:\n{exc}")
            return False

        self.preview.setPlainText(
            json.dumps(message, indent=2, ensure_ascii=False) +
            ("\n\nERRORS:\n- " + "\n- ".join(errors) if errors else "\n\nValidation passed.")
        )
        return not errors

    def send_manifest(self):
        if not self.validate():
            QMessageBox.warning(
                self,
                "Manifest invalid",
                "Perbaiki kesalahan konfigurasi sebelum mengirim manifest.",
            )
            return

        try:
            slave_id = self._target_slave_id()
            message = self.build()
        except (TypeError, ValueError, KeyError) as exc:
            QMessageBox.critical(self, "Manifest build failed", str(exc))
            return

        device = self.app.devices.get_by_slave_id(slave_id)
        if device and self.app.protocol.send_json(device.peer, message):
            QMessageBox.information(
                self,
                "Manifest sent",
                f"Manifest untuk Slave ID {slave_id} berhasil dikirim. Periksa runtime_manifest_ack dan log firmware.",
            )
