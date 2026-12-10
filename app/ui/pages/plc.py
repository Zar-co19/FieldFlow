"""FieldFlow PLC Engineering: distributed I/O and modular POU/ST project editor."""
import json
import html
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QLineEdit,
    QSpinBox, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QTextEdit, QSplitter, QMessageBox, QTreeWidget,
    QTreeWidgetItem, QInputDialog, QFileDialog, QTabWidget,
)

from app.ui.components.common import make_panel
from app.runtime.io_address import parse_absolute_io_address
from app.plc.project_model import PLCProject, POU
from app.plc.project_runtime import ProjectRuntime


DEFAULT_FB_SEQUENCE = """FUNCTION_BLOCK FB_SEQUENCE
VAR_INPUT
    Start : BOOL;
END_VAR
VAR_OUTPUT
    Relay1 : BOOL;
    Relay2 : BOOL;
    Relay3 : BOOL;
END_VAR
VAR
    Timer_1 : TON;
    Timer_2 : TON;
END_VAR

Timer_1(IN := Start, PT := T#3S);
Timer_2(IN := Timer_1.Q, PT := T#3S);

Relay1 := Start;
Relay2 := Timer_1.Q;
Relay3 := Timer_2.Q;

END_FUNCTION_BLOCK
"""

DEFAULT_MAIN = """PROGRAM MAIN
VAR
    Sequence_1 : FB_SEQUENCE;
END_VAR

// NIO7 is the physical push button input in this test.
Sequence_1(Start := NIO7);

%Q.0x21.0 := Sequence_1.Relay1;
%Q.0x21.1 := Sequence_1.Relay2;
%Q.0x21.2 := Sequence_1.Relay3;

END_PROGRAM
"""

DEFAULT_FUNCTION = """FUNCTION SCALE_VALUE : REAL
VAR_INPUT
    Input_Value : REAL;
    Factor : REAL;
END_VAR

SCALE_VALUE := Input_Value * Factor;

END_FUNCTION
"""

DEFAULT_GVL = """VAR_GLOBAL
    System_Enable : BOOL := TRUE;
    Cycle_Count : DINT := 0;
END_VAR
"""

DEFAULT_DUT = """TYPE T_MACHINE_STATE : STRUCT
    Running : BOOL;
    Step : INT;
END_STRUCT
END_TYPE
"""


def create_default_project():
    project = PLCProject(name="FieldFlow_Project")
    project.add_pou(POU("MAIN", "PROGRAM", "ST", DEFAULT_MAIN))
    project.add_pou(POU("FB_SEQUENCE", "FUNCTION_BLOCK", "ST", DEFAULT_FB_SEQUENCE))
    project.add_pou(POU("SCALE_VALUE", "FUNCTION", "ST", DEFAULT_FUNCTION))
    project.gvls["GVL_GLOBAL"] = DEFAULT_GVL
    project.duts["T_MACHINE_STATE"] = DEFAULT_DUT
    return project


class PLCPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.runtime = ProjectRuntime(scan_period_ms=50)
        self.project_path = Path.cwd() / "plc_project.json"
        self.project = self._load_project()
        self.selected_node = None
        self._last_outputs = {}
        self._last_inputs = {}
        self._compiled = False
        self._online_mode = False
        self._last_online_html = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(10)
        panel, panel_layout = make_panel(
            "PLC Engineering · POU / Distributed I/O",
            "PROGRAM · FUNCTION_BLOCK · FUNCTION · GVL · DUT · Central ST Runtime",
        )
        root.addWidget(panel)

        top = QHBoxLayout()
        self.slave = QComboBox()
        self.slave.setMinimumWidth(150)
        self.refresh_btn = QPushButton("Refresh Slaves")
        self.refresh_btn.clicked.connect(self.refresh_slaves)
        top.addWidget(QLabel("Target Slave ID"))
        top.addWidget(self.slave)
        top.addWidget(self.refresh_btn)
        top.addStretch()
        self.project_label = QLabel(self.project.name)
        top.addWidget(self.project_label)
        panel_layout.addLayout(top)

        # Main workspace: POU editor is the default; hardware mapping is secondary.
        self.tabs = QTabWidget()

        # ---------------- POU / ST workspace ----------------
        project_tab = QWidget()
        project_layout = QVBoxLayout(project_tab)
        project_layout.setContentsMargins(0, 0, 0, 0)
        project_layout.setSpacing(8)

        toolbar = QHBoxLayout()
        for label, callback in [
            ("+ PROGRAM", lambda: self.add_pou("PROGRAM")),
            ("+ FUNCTION_BLOCK", lambda: self.add_pou("FUNCTION_BLOCK")),
            ("+ FUNCTION", lambda: self.add_pou("FUNCTION")),
            ("+ GVL", self.add_gvl),
            ("+ DUT", self.add_dut),
        ]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            toolbar.addWidget(button)
        toolbar.addStretch()
        self.save_btn = QPushButton("Save Project")
        self.save_btn.clicked.connect(self.save_project)
        toolbar.addWidget(self.save_btn)
        self.open_btn = QPushButton("Open Project")
        self.open_btn.clicked.connect(self.open_project)
        toolbar.addWidget(self.open_btn)
        project_layout.addLayout(toolbar)

        editor_split = QSplitter(Qt.Orientation.Horizontal)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabel("PLC Project")
        self.tree.setMinimumWidth(220)
        self.tree.itemClicked.connect(self.on_tree_item_clicked)
        editor_split.addWidget(self.tree)

        editor_panel = QWidget()
        editor_layout = QVBoxLayout(editor_panel)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        editor_title_row = QHBoxLayout()
        self.editor_title = QLabel("Select a POU, GVL or DUT")
        self.editor_mode_label = QLabel("EDIT MODE · OFFLINE")
        self.editor_mode_label.setObjectName("HardwareSummary")
        editor_title_row.addWidget(self.editor_title)
        editor_title_row.addStretch()
        editor_title_row.addWidget(self.editor_mode_label)
        editor_layout.addLayout(editor_title_row)
        self.editor = QTextEdit()
        self.editor.setStyleSheet(
            "QTextEdit { font-family: Consolas, 'Courier New'; font-size: 13px; "
            "background:#06111f; color:#d9e9f7; border:1px solid #16496b; }"
        )
        editor_layout.addWidget(self.editor)
        editor_split.addWidget(editor_panel)
        editor_split.setSizes([250, 1000])
        project_layout.addWidget(editor_split, 1)
        self.tabs.addTab(project_tab, "POU / ST Editor")

        # ---------------- Hardware mapping workspace ----------------
        io_tab = QWidget()
        io_layout = QVBoxLayout(io_tab)
        io_layout.setContentsMargins(0, 0, 0, 0)
        io_layout.setSpacing(8)
        io_intro = QLabel(
            "Discovered hardware mapping · Automatic discovery remains active. "
            "Use this workspace to inspect and validate output addresses."
        )
        io_intro.setWordWrap(True)
        io_layout.addWidget(io_intro)

        self.hardware_summary = QLabel("Hardware inventory: waiting for selected Slave")
        self.hardware_summary.setObjectName("HardwareSummary")
        io_layout.addWidget(self.hardware_summary)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            "Symbol / Instance", "Direction", "Absolute Address",
            "Backend", "Channel", "Active Level",
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, 6):
            self.table.horizontalHeader().setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        io_layout.addWidget(self.table, 1)

        io_buttons = QHBoxLayout()
        for label, callback in [
            ("+ Add Relay Output", self.add_relay_row),
            ("Remove Selected", self.remove_io_row),
            ("Validate I/O", self.validate_io),
        ]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            io_buttons.addWidget(button)
        io_layout.addLayout(io_buttons)
        self.tabs.addTab(io_tab, "Hardware Mapping")

        # ---------------- Compiler / runtime log ----------------
        monitor_tab = QWidget()
        monitor_layout = QVBoxLayout(monitor_tab)
        monitor_layout.setContentsMargins(0, 0, 0, 0)
        self.monitor = QTextEdit()
        self.monitor.setReadOnly(True)
        monitor_layout.addWidget(self.monitor)
        self.tabs.addTab(monitor_tab, "Compiler / Runtime Log")

        # ---------------- Online variable watch ----------------
        watch_tab = QWidget()
        watch_layout = QVBoxLayout(watch_tab)
        watch_layout.setContentsMargins(0, 0, 0, 0)
        watch_layout.setSpacing(8)
        self.watch_summary = QLabel("OFFLINE · Compile project to inspect variables")
        self.watch_summary.setObjectName("HardwareSummary")
        watch_layout.addWidget(self.watch_summary)
        self.watch_table = QTableWidget(0, 4)
        self.watch_table.setHorizontalHeaderLabels(["Variable", "Type", "Live Value", "Scope"])
        self.watch_table.setAlternatingRowColors(True)
        self.watch_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.watch_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.watch_table.verticalHeader().setVisible(False)
        self.watch_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.watch_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.watch_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.watch_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        watch_layout.addWidget(self.watch_table, 1)
        self.tabs.addTab(watch_tab, "Online Watch")

        panel_layout.addWidget(self.tabs, 1)

        controls = QHBoxLayout()
        self.compile_btn = QPushButton("Compile Project")
        self.compile_btn.clicked.connect(self.compile_program)
        self.run_btn = QPushButton("RUN")
        self.run_btn.setObjectName("Primary")
        self.run_btn.clicked.connect(self.start_program)
        self.stop_btn = QPushButton("STOP")
        self.stop_btn.clicked.connect(self.stop_program)
        self.status = QLabel("STOPPED · Project not compiled")
        controls.addWidget(self.compile_btn)
        controls.addWidget(self.run_btn)
        controls.addWidget(self.stop_btn)
        controls.addStretch()
        controls.addWidget(self.status)
        panel_layout.addLayout(controls)

        self.scan_timer = QTimer(self)
        self.scan_timer.setInterval(50)
        self.scan_timer.timeout.connect(self.scan_cycle)
        self.watch_refresh_timer = QTimer(self)
        self.watch_refresh_timer.setInterval(100)
        self.watch_refresh_timer.timeout.connect(self.refresh_watch)
        self.watch_refresh_timer.start()
        self.app.protocol.message_received.connect(self.on_message)
        self.app.protocol.client_connected.connect(lambda *_: self.refresh_slaves())
        self.app.protocol.client_disconnected.connect(lambda *_: self.refresh_slaves())

        self.rebuild_tree()
        self.select_main()
        self.refresh_slaves()

    # ---------------- project persistence ----------------
    def _load_project(self):
        if self.project_path.exists():
            try:
                return PLCProject.load(self.project_path)
            except Exception as exc:
                QMessageBox.warning(self, "Project Load", f"Project file gagal dibaca; menggunakan project baru.\n{exc}")
        return create_default_project()

    def save_project(self):
        self._save_editor_to_project()
        try:
            self.project.save(self.project_path)
            self.project_label.setText(self.project.name)
            self.log(f"Project saved: {self.project_path}")
        except Exception as exc:
            QMessageBox.warning(self, "Save Project", str(exc))

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open PLC Project", str(Path.cwd()), "FieldFlow PLC Project (*.json)")
        if not path: return
        try:
            self._save_editor_to_project()
            self.project = PLCProject.load(path)
            self.project_path = Path(path)
            self.project_label.setText(self.project.name)
            self._compiled = False
            self.rebuild_tree()
            self.select_main()
            self.log(f"Project opened: {path}")
        except Exception as exc:
            QMessageBox.warning(self, "Open Project", str(exc))

    def _save_editor_to_project(self):
        # Online source is rendered HTML for monitoring; never save it as ST.
        if self._online_mode or not self.selected_node: return
        kind, name = self.selected_node
        source = self.editor.toPlainText()
        if kind == "POU" and name in self.project.pous:
            self.project.pous[name].source = source
        elif kind == "GVL" and name in self.project.gvls:
            self.project.gvls[name] = source
        elif kind == "DUT" and name in self.project.duts:
            self.project.duts[name] = source
        self._compiled = False

    def rebuild_tree(self):
        self.tree.clear()
        pou_root = QTreeWidgetItem(["POU"])
        gvl_root = QTreeWidgetItem(["GVL"])
        dut_root = QTreeWidgetItem(["DUT"])
        self.tree.addTopLevelItem(pou_root)
        self.tree.addTopLevelItem(gvl_root)
        self.tree.addTopLevelItem(dut_root)
        for name, pou in self.project.pous.items():
            item = QTreeWidgetItem([f"{name}  [{pou.pou_type}]"])
            item.setData(0, Qt.ItemDataRole.UserRole, ("POU", name))
            pou_root.addChild(item)
        for name in self.project.gvls:
            item = QTreeWidgetItem([name])
            item.setData(0, Qt.ItemDataRole.UserRole, ("GVL", name))
            gvl_root.addChild(item)
        for name in self.project.duts:
            item = QTreeWidgetItem([name])
            item.setData(0, Qt.ItemDataRole.UserRole, ("DUT", name))
            dut_root.addChild(item)
        self.tree.expandAll()

    def select_main(self):
        root = self.tree.topLevelItem(0)
        if root and root.childCount():
            item = next((root.child(i) for i in range(root.childCount()) if root.child(i).data(0, Qt.ItemDataRole.UserRole) == ("POU", "MAIN")), root.child(0))
            self.tree.setCurrentItem(item)
            self.on_tree_item_clicked(item, 0)

    def on_tree_item_clicked(self, item, _column):
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if not data: return
        self._save_editor_to_project()
        self.selected_node = tuple(data)
        kind, name = self.selected_node
        if kind == "POU":
            source = self.project.pous[name].source
            self.editor_title.setText(f"{name} · {self.project.pous[name].pou_type} · Structured Text")
        elif kind == "GVL":
            source = self.project.gvls[name]
            self.editor_title.setText(f"{name} · Global Variable List")
        else:
            source = self.project.duts[name]
            self.editor_title.setText(f"{name} · Data Unit Type")
        self.editor.blockSignals(True)
        self.editor.setReadOnly(self._online_mode)
        self.editor.setPlainText(source)
        self.editor.blockSignals(False)
        self._last_online_html = ""
        if self._online_mode:
            self.refresh_online_editor()

    # ---------------- project object creation ----------------
    def add_pou(self, pou_type):
        name, ok = QInputDialog.getText(self, f"Add {pou_type}", "POU name:")
        if not ok: return
        name = name.strip()
        if not name: return
        if name in self.project.pous:
            QMessageBox.warning(self, "Add POU", f"POU {name} sudah ada.")
            return
        if pou_type == "PROGRAM":
            source = f"PROGRAM {name}\nVAR\nEND_VAR\n\nEND_PROGRAM\n"
        elif pou_type == "FUNCTION_BLOCK":
            source = f"FUNCTION_BLOCK {name}\nVAR_INPUT\nEND_VAR\nVAR_OUTPUT\nEND_VAR\nVAR\nEND_VAR\n\nEND_FUNCTION_BLOCK\n"
        else:
            return_type, accepted = QInputDialog.getItem(self, "Function Return Type", "Return type:", ["BOOL", "INT", "DINT", "REAL", "LREAL"], 4, False)
            if not accepted: return
            source = f"FUNCTION {name} : {return_type}\nVAR_INPUT\nEND_VAR\n\n{name} := 0;\nEND_FUNCTION\n"
        try:
            self.project.add_pou(POU(name, pou_type, "ST", source))
            self.rebuild_tree()
            self._select_node("POU", name)
            self.log(f"Added {pou_type}: {name}")
        except Exception as exc:
            QMessageBox.warning(self, "Add POU", str(exc))

    def add_gvl(self):
        name, ok = QInputDialog.getText(self, "Add GVL", "GVL name:")
        if not ok or not name.strip(): return
        name = name.strip()
        if name in self.project.gvls:
            QMessageBox.warning(self, "Add GVL", "Nama GVL sudah ada."); return
        self.project.gvls[name] = "VAR_GLOBAL\nEND_VAR\n"
        self.rebuild_tree(); self._select_node("GVL", name)

    def add_dut(self):
        name, ok = QInputDialog.getText(self, "Add DUT", "DUT name:")
        if not ok or not name.strip(): return
        name = name.strip()
        if name in self.project.duts:
            QMessageBox.warning(self, "Add DUT", "Nama DUT sudah ada."); return
        self.project.duts[name] = f"TYPE {name} : STRUCT\n    Enabled : BOOL;\n    Value : REAL;\nEND_STRUCT\nEND_TYPE\n"
        self.rebuild_tree(); self._select_node("DUT", name)

    def _select_node(self, kind, name):
        for index in range(self.tree.topLevelItemCount()):
            root = self.tree.topLevelItem(index)
            for child_index in range(root.childCount()):
                child = root.child(child_index)
                if child.data(0, Qt.ItemDataRole.UserRole) == (kind, name):
                    self.tree.setCurrentItem(child)
                    self.on_tree_item_clicked(child, 0)
                    return

    # ---------------- slave / distributed I/O ----------------
    def refresh_slaves(self):
        old = self.slave.currentData()
        self.slave.blockSignals(True)
        self.slave.clear()
        devices = sorted(
            (d for d in self.app.devices.all_devices() if d.status == "Online" and d.slave_id not in ("Unknown", "-")),
            key=lambda d: int(d.slave_id) if str(d.slave_id).isdigit() else 9999,
        )
        for device in devices:
            sid = int(device.slave_id) if str(device.slave_id).isdigit() else device.slave_id
            self.slave.addItem(f"Slave ID {device.slave_id}", sid)
        if old is not None:
            index = self.slave.findData(old)
            if index >= 0: self.slave.setCurrentIndex(index)
        self.slave.blockSignals(False)
        self.populate_discovered_io()

    def populate_discovered_io(self):
        slave_id = self.slave.currentData()
        device = self.app.devices.get_by_slave_id(slave_id) if slave_id is not None else None
        inventory = device.hardware_inventory if device else {}
        rows = []
        for hardware in inventory.get("devices", []):
            if str(hardware.get("device_type", "")).upper() != "PCF8574": continue
            address = str(hardware.get("address", ""))
            if address.lower() == "0x20": continue
            for channel in hardware.get("channels", []):
                if str(channel.get("direction", "")).upper() != "OUTPUT": continue
                absolute = channel.get("absolute_address")
                if absolute: rows.append((channel.get("name", "Relay"), absolute, int(absolute.rsplit(".", 1)[1]) + 1))
        self.table.setRowCount(0)
        native_ready = 0
        native_blocked = 0
        for hardware in inventory.get("devices", []):
            if str(hardware.get("device_type", "")).upper() == "NATIVE_GPIO":
                for channel in hardware.get("channels", []):
                    state = str(channel.get("status", "")).upper()
                    if state == "READY":
                        native_ready += 1
                    elif state:
                        native_blocked += 1
        if hasattr(self, "hardware_summary"):
            self.hardware_summary.setText(
                f"Slave {slave_id if slave_id is not None else '-'} · "
                f"{len(rows)} discovered output(s) · "
                f"{native_ready} native input(s) ready · "
                f"{native_blocked} blocked channel(s)"
            )
        for symbol, absolute, channel_number in rows:
            row = self.table.rowCount(); self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(symbol))
            direction = QComboBox(); direction.addItems(["OUTPUT"]); self.table.setCellWidget(row, 1, direction)
            address = QLineEdit(absolute); self.table.setCellWidget(row, 2, address)
            backend = QComboBox(); backend.addItems(["PCF8574"]); self.table.setCellWidget(row, 3, backend)
            channel = QSpinBox(); channel.setRange(1, 255); channel.setValue(channel_number); self.table.setCellWidget(row, 4, channel)
            active = QComboBox(); active.addItem("LOW (0)", 0); active.addItem("HIGH (1)", 1); self.table.setCellWidget(row, 5, active)
        if rows: self.log(f"Auto-discovery: {len(rows)} PCF8574 output(s) from Slave {slave_id}.")

    def add_relay_row(self):
        row = self.table.rowCount(); self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(f"Relay_{row + 1}"))
        direction = QComboBox(); direction.addItems(["OUTPUT"]); self.table.setCellWidget(row, 1, direction)
        address = QLineEdit(f"%Q.0x21.{row % 8}"); self.table.setCellWidget(row, 2, address)
        backend = QComboBox(); backend.addItems(["PCF8574"]); self.table.setCellWidget(row, 3, backend)
        channel = QSpinBox(); channel.setRange(1, 255); channel.setValue(row + 1); self.table.setCellWidget(row, 4, channel)
        active = QComboBox(); active.addItem("LOW (0)", 0); active.addItem("HIGH (1)", 1); self.table.setCellWidget(row, 5, active)

    def remove_io_row(self):
        row = self.table.currentRow()
        if row >= 0: self.table.removeRow(row)

    def _collect_io(self):
        items, seen_addresses, seen_channels = [], set(), set()
        for row in range(self.table.rowCount()):
            symbol_item = self.table.item(row, 0)
            if symbol_item is None: raise ValueError(f"Row {row + 1}: symbol kosong")
            symbol = symbol_item.text().strip()
            address = parse_absolute_io_address(self.table.cellWidget(row, 2).text())
            if address.area != "Q" or address.is_native: raise ValueError(f"{address.canonical} bukan output PCF")
            if address.device_address == 0x20: raise ValueError("Alamat 0x20 dicadangkan untuk tombol OLED")
            if address.canonical in seen_addresses: raise ValueError(f"Alamat duplikat: {address.canonical}")
            seen_addresses.add(address.canonical)
            channel = self.table.cellWidget(row, 4).value()
            if channel in seen_channels: raise ValueError(f"Channel duplikat: {channel}")
            seen_channels.add(channel)
            active = self.table.cellWidget(row, 5).currentData()
            items.append({"instance_id": symbol, "title": symbol, "channel": channel,
                          "backend": "PCF8574", "i2c_address": f"0x{address.device_address:02X}",
                          "pcf_pin": address.bit, "active_level": int(active), "initial_state": False,
                          "absolute_address": address.canonical})
        return items

    def validate_io(self):
        try:
            items = self._collect_io()
            selected = self.app.devices.get_by_slave_id(self.slave.currentData())
            discovered = {str(x.get("address", "")).lower() for x in (selected.hardware_inventory.get("devices", []) if selected else []) if str(x.get("device_type", "")).upper() == "PCF8574"}
            for item in items:
                parsed = parse_absolute_io_address(item["absolute_address"])
                if f"0x{parsed.device_address:02x}" not in discovered:
                    raise ValueError(f"Hardware {parsed.canonical} belum ditemukan pada inventory Slave terpilih")
            self.log("I/O validation PASSED\n" + "\n".join(f"{x['absolute_address']} -> Slave {self.slave.currentData()} / channel {x['channel']}" for x in items))
            return True
        except Exception as exc:
            QMessageBox.warning(self, "I/O validation failed", str(exc)); return False

    def _send_slave(self, slave_id, message):
        device = self.app.devices.get_by_slave_id(slave_id)
        return self.app.protocol.send_json(device.peer, message) if device else False

    # ---------------- compiler / runtime ----------------
    def compile_program(self):
        self._save_editor_to_project()
        try:
            count = self.runtime.load(self.project)
            self._compiled = True
            # Publish declared GVL values immediately after compilation.
            # This makes PLC variables selectable in HMI Builder before RUN.
            self._publish_hmi_variables()
            self.status.setText(f"COMPILED · {count} ST instruction(s)")
            self.tabs.setCurrentIndex(2)
            self.log(
                f"PROJECT COMPILE SUCCESS\nPOU: {len(self.project.pous)}\n"
                f"GVL: {len(self.project.gvls)}\nDUT: {len(self.project.duts)}\n"
                "Supported ST subset: assignments, IF/ELSE, arithmetic, comparisons, "
                "named FUNCTION_BLOCK calls, FUNCTION calls, TON/TOF/TP, R_TRIG/F_TRIG and TIME literals."
            )
            return True
        except Exception as exc:
            self._compiled = False
            self.status.setText("COMPILE ERROR")
            self.tabs.setCurrentIndex(2)
            self.log(f"COMPILE ERROR\n{exc}")
            QMessageBox.warning(self, "PLC Project Compile Error", str(exc))
            return False

    def start_program(self):
        if not self._compiled and not self.compile_program(): return
        if self.slave.currentData() is None:
            QMessageBox.warning(self, "No Slave", "Pilih Slave ID online terlebih dahulu."); return
        if not self.validate_io(): return
        self.runtime.running = True
        self._online_mode = True
        self.editor.setReadOnly(True)
        self.editor_mode_label.setText("ONLINE MONITORING · READ ONLY")
        self._last_online_html = ""
        self.scan_timer.start()
        self.status.setText("RUNNING · 50 ms central scan")
        self.tabs.setCurrentIndex(0)
        self.refresh_watch()
        self.refresh_online_editor()
        self.log(f"PLC RUNTIME STARTED · Slave {self.slave.currentData()}")

    def stop_program(self):
        self.runtime.running = False
        self.scan_timer.stop()
        self._online_mode = False
        self.editor.setReadOnly(False)
        self.editor_mode_label.setText("EDIT MODE · OFFLINE")
        self._last_online_html = ""
        # Restore the selected POU's editable source after leaving online mode.
        if self.selected_node and self.selected_node[0] == "POU":
            pou = self.project.pous.get(self.selected_node[1])
            if pou:
                self.editor.blockSignals(True)
                self.editor.setPlainText(pou.source)
                self.editor.blockSignals(False)
        self.status.setText("STOPPED")
        for address in list(self._last_outputs):
            self._write_output(address, False)
            self.runtime.outputs[address] = False
            self._last_outputs[address] = False
        self.refresh_watch()
        self.log("PLC RUNTIME STOPPED")

    def scan_cycle(self):
        try:
            # Inject Native GPIO Process Image values into the central variable scope.
            for index in range(1, 9):
                self.runtime.variables[f"NIO{index}"] = bool(self._last_inputs.get(f"%I.NIO{index}", False))
            # Preserve ETL-to-ST aliases without overwriting PLC-owned GVLs.
            # GVL values may also be published into app.variables for HMI display.
            # If we blindly copy those registry values back before every scan,
            # a momentary HMI write (e.g. HMI_Start := TRUE) is overwritten by
            # the previous published value (usually FALSE) before MAIN can read it.
            gvl_names = {
                str(name).casefold()
                for name in (self.runtime.compiler.gvl_values if self.runtime.compiler else {})
            }
            for source_name, record in self.app.variables.values.items():
                alias = str(source_name).replace(".", "_").replace("-", "_")
                # PLC GVLs are owned by the PLC runtime; only ETL/sensor aliases
                # should be injected from the shared variable registry.
                if alias.casefold() in gvl_names:
                    continue
                self.runtime.variables[alias] = record.get("value")
            outputs = self.runtime.scan(self._read_input)
            for address, value in outputs.items():
                if self._last_outputs.get(address) != value:
                    if self._write_output(address, value):
                        self._last_outputs[address] = value
            self._publish_hmi_variables()
        except Exception as exc:
            self.stop_program()
            self.status.setText("RUNTIME ERROR")
            self.log(f"RUNTIME ERROR\n{exc}")

    def _publish_hmi_variables(self):
        """Expose PLC runtime values through the shared HMI variable registry."""
        if not self.runtime.compiler:
            return
        changed = []
        for row in self.runtime.watch_snapshot():
            scope = str(row.get("scope", ""))
            # Publish operator setpoints (GVL) and the output process image.
            # Output addresses are display-only; write_hmi_variable still
            # restricts operator writes to declared GVL variables.
            if scope not in {"GVL", "OUTPUT"}:
                continue
            name = str(row.get("name", ""))
            if not name:
                continue
            value = row.get("raw_value")
            previous = self.app.variables.values.get(name, {})
            if previous.get("value") != value or previous.get("source") != "PLC Runtime":
                self.app.variables.values[name] = {
                    "name": name,
                    "value": value,
                    "type": row.get("type", "VAR"),
                    "scope": scope,
                    "source": "PLC Runtime",
                    "quality": "Good",
                }
                changed.append(name)
        if changed:
            self.app.hmi_binding.notify_updated(changed)

    def write_hmi_variable(self, variable_name, value):
        """Write an HMI operator value to a declared PLC GVL variable.

        Only compiled VAR_GLOBAL values are writable in this phase. Sensor
        ETL aliases, physical inputs, POU locals, FB internals and I/O addresses
        are read-only from HMI.
        """
        if not self.runtime.running or not self.runtime.compiler:
            return False

        name = str(variable_name or "").strip()
        if not name or name.startswith("%"):
            return False

        if name not in self.runtime.compiler.gvl_values:
            return False
        if name not in self.runtime.variables:
            return False

        try:
            current = self.runtime.variables[name]
            self.runtime.variables[name] = self._coerce_hmi_value(value, current)
            return True
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _coerce_hmi_value(value, current):
        if isinstance(current, bool):
            if isinstance(value, str):
                lowered = value.strip().lower()
                if lowered in {"true", "1", "on", "yes"}: return True
                if lowered in {"false", "0", "off", "no"}: return False
                raise ValueError("Nilai BOOL tidak valid")
            return bool(value)
        if isinstance(current, int) and not isinstance(current, bool):
            return int(float(value))
        if isinstance(current, float):
            return float(value)
        if isinstance(current, str):
            return str(value)
        return value

    def _read_input(self, address):
        try: canonical = parse_absolute_io_address(address).canonical
        except ValueError: canonical = str(address).upper()
        return bool(self._last_inputs.get(canonical, False))

    def _write_output(self, address, value):
        try:
            parsed = parse_absolute_io_address(address)
        except ValueError: return False
        if parsed.area != "Q" or parsed.is_native: return False
        slave_id = self.slave.currentData()
        device = self.app.devices.get_by_slave_id(slave_id) if slave_id is not None else None
        if not device: return False
        inventory = device.hardware_inventory or {}
        detected = any(
            str(hw.get("device_type", "")).upper() == "PCF8574"
            and int(str(hw.get("address", "0x00")), 16) == parsed.device_address
            for hw in inventory.get("devices", [])
        )
        if not detected:
            self.log(f"OUTPUT BLOCKED: PCF8574 0x{parsed.device_address:02X} tidak ditemukan pada Slave {slave_id}")
            return False
        message = {
            "type": "hardware_command", "slave_id": int(slave_id),
            "payload": {"module_type": "RELAY_8CH", "channel": parsed.bit + 1, "state": bool(value)},
        }
        sent = self._send_slave(slave_id, message)
        if sent: self.log(f"TX {parsed.canonical} := {'TRUE' if value else 'FALSE'} → Slave {slave_id}, channel {parsed.bit + 1}")
        return sent

    # ---------------- inbound TCP messages ----------------
    def on_message(self, peer, message):
        if not isinstance(message, dict): return
        message_type = message.get("type")
        if message_type == "hardware_inventory":
            sid = str(message.get("slave_id", ""))
            self.log(f"Hardware inventory received from Slave {sid}")
            self.refresh_slaves()
            return
        if message_type != "io_data": return
        selected_slave = self.slave.currentData()
        message_slave = message.get("slave_id")
        if selected_slave is None or message_slave is None or str(selected_slave) != str(message_slave): return
        address = message.get("address")
        if not address: return
        try:
            parsed = parse_absolute_io_address(address)
            if parsed.area != "I": return
            canonical = parsed.canonical
            value = bool(message.get("value", False))
            previous = self._last_inputs.get(canonical)
            self._last_inputs[canonical] = value
            if previous != value: self.log(f"INPUT {canonical} := {'TRUE' if value else 'FALSE'}")
        except ValueError:
            return

    def refresh_watch(self):
        if not hasattr(self, "watch_table"):
            return
        try:
            rows = self.runtime.watch_snapshot() if self.runtime.compiler else []
            # Native input aliases and absolute input addresses are shown explicitly.
            for index in range(1, 9):
                address = f"%I.NIO{index}"
                value = bool(self._last_inputs.get(address, False))
                rows.append({
                    "name": address, "type": "BOOL",
                    "value": "TRUE" if value else "FALSE",
                    "scope": "NATIVE INPUT",
                })
            for address, value in sorted(self._last_inputs.items()):
                if address.startswith("%I.") and not address.startswith("%I.NIO"):
                    rows.append({
                        "name": address, "type": "BOOL",
                        "value": "TRUE" if bool(value) else "FALSE",
                        "scope": "DISTRIBUTED INPUT",
                    })

            self.watch_table.setUpdatesEnabled(False)
            self.watch_table.setRowCount(len(rows))
            for row_index, record in enumerate(rows):
                values = (
                    record.get("name", ""),
                    record.get("type", ""),
                    record.get("value", ""),
                    record.get("scope", ""),
                )
                for column, value in enumerate(values):
                    item = QTableWidgetItem(str(value))
                    if column == 2:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.watch_table.setItem(row_index, column, item)
            self.watch_table.setUpdatesEnabled(True)

            metrics = self.runtime.runtime_metrics()
            state = "RUNNING" if metrics["running"] else "STOPPED"
            self.watch_summary.setText(
                f"{state}  ·  Scan #{metrics['scan_count']}  ·  "
                f"Target {self.slave.currentText() or '-'}  ·  "
                f"Configured {metrics['scan_period_ms']:.0f} ms  ·  "
                f"Actual interval {metrics['scan_interval_ms']:.1f} ms  ·  "
                f"Execution {metrics['scan_duration_ms']:.2f} ms  ·  "
                f"{len(rows)} watched values"
            )
            if self._online_mode:
                self.refresh_online_editor()
        except Exception as exc:
            if hasattr(self, "watch_summary"):
                self.watch_summary.setText(f"WATCH UPDATE ERROR · {exc}")

    def refresh_online_editor(self):
        """Render the selected ST POU with last-scan execution trace overlays."""
        if not self._online_mode or not self.selected_node or self.selected_node[0] != "POU":
            return
        pou_name = self.selected_node[1]
        pou = self.project.pous.get(pou_name)
        if not pou or pou.language != "ST":
            self.editor_mode_label.setText("ONLINE · LD MONITOR NOT AVAILABLE")
            return

        events = [event for event in self.runtime.execution_trace
                  if str(event.get("pou", "")).casefold() == pou_name.casefold()]
        by_line = {}
        for event in events:
            by_line.setdefault(int(event.get("line", 0)), []).append(event)

        palette = {
            "CONDITION_TRUE": ("#123D2A", "#D9FFE6", "#54D68B"),
            "CONDITION_FALSE": ("#49351B", "#FFE7B5", "#E6A23C"),
            "EXECUTED": ("#123650", "#E2F5FF", "#35BCE8"),
            "BRANCH_ACTIVE": ("#123D2A", "#D9FFE6", "#54D68B"),
            "SKIPPED": ("#111D2B", "#71869A", "#34495E"),
            "STRUCTURE": ("#0B1B2A", "#9FB6C9", "#29465E"),
        }
        rendered = []
        for line_no, source_line in enumerate(pou.source.splitlines(), start=1):
            line_events = by_line.get(line_no, [])
            state = line_events[-1].get("state", "") if line_events else ""
            background, foreground, accent = palette.get(state, ("#06111F", "#D9E9F7", "#06111F"))
            safe_line = html.escape(source_line) if source_line else "&nbsp;"
            annotations = []
            for event in line_events:
                annotation = str(event.get("annotation", "")).strip()
                if annotation:
                    instance_path = event.get("instance_path", pou_name)
                    if instance_path and instance_path != pou_name:
                        annotation = f"[{instance_path}] {annotation}"
                    annotations.append(annotation)
            safe_annotation = html.escape(" | ".join(annotations))
            line_number = f"{line_no:03d}"
            if line_events:
                row = (
                    f'<div style="background:{background};border-left:3px solid {accent};'
                    f'padding:2px 6px;white-space:pre;">'
                    f'<span style="color:#617C93;">{line_number}</span>  '
                    f'<span style="color:{foreground};">{safe_line}</span>'
                    f'<span style="color:#67D7F5;margin-left:18px;">  {safe_annotation}</span>'
                    f'</div>'
                )
            else:
                row = (
                    f'<div style="background:#06111F;padding:2px 6px;white-space:pre;">'
                    f'<span style="color:#617C93;">{line_number}</span>  '
                    f'<span style="color:#D9E9F7;">{safe_line}</span></div>'
                )
            rendered.append(row)

        header = (
            '<div style="font-family:Consolas,monospace;font-size:12px;line-height:1.55;">'
            '<div style="color:#67D7F5;padding:4px 6px;">ONLINE EXECUTION TRACE · '
            f'SCAN #{self.runtime.trace_scan_count}</div>'
        )
        document = header + "\n".join(rendered) + "</div>"
        if document != self._last_online_html:
            scrollbar = self.editor.verticalScrollBar()
            old_value = scrollbar.value()
            self.editor.setHtml(document)
            scrollbar.setValue(old_value)
            self._last_online_html = document
        self.editor_mode_label.setText(
            f"ONLINE MONITORING · SCAN #{self.runtime.trace_scan_count} · READ ONLY"
        )

    def log(self, message):
        self.monitor.append(str(message))
