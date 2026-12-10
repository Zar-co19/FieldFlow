
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTreeWidget,
    QTreeWidgetItem,
    QPushButton,
    QHeaderView,
)

from app.ui.components.common import make_panel


class DevicesPage(QWidget):
    """
    FieldFlow Hardware Device Tree.

    Features:
    - Incremental tree update (no tree.clear during refresh)
    - Preserve expanded/collapsed state
    - Preserve selected node
    - Preserve scroll position
    - Update device status without rebuilding the tree
    - Refresh inventory only when relevant events occur
    """

    ITEM_KEY_ROLE = Qt.ItemDataRole.UserRole

    def __init__(self, app):
        super().__init__()

        self.app = app

        # Store tree items by stable logical key.
        self._items = {}

        # Build UI.
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(18, 18, 18, 18)

        panel, layout = make_panel(
            "Devices",
            "Automatic hardware discovery · Slave / Bus / Module / Channel"
        )

        root_layout.addWidget(panel)

        # Toolbar.
        toolbar = QHBoxLayout()

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.refresh_inventory)

        toolbar.addWidget(self.refresh_button)
        toolbar.addStretch()

        layout.addLayout(toolbar)

        # Hardware tree.
        self.tree = QTreeWidget()

        self.tree.setHeaderLabels([
            "Hardware",
            "Address / Channel",
            "Direction",
            "Status",
        ])

        self.tree.header().setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.Stretch
        )

        for col in (1, 2, 3):
            self.tree.header().setSectionResizeMode(
                col,
                QHeaderView.ResizeMode.ResizeToContents
            )

        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)

        layout.addWidget(self.tree)

        # Connect TCP events.
        self.app.protocol.message_received.connect(
            self._on_message
        )

        self.app.protocol.client_connected.connect(
            self._on_connection_changed
        )

        self.app.protocol.client_disconnected.connect(
            self._on_connection_changed
        )

        # Status-only timer.
        # Does NOT rebuild the Device Tree.
        self.status_timer = QTimer(self)
        self.status_timer.setInterval(2000)
        self.status_timer.timeout.connect(
            self.refresh_status_only
        )
        self.status_timer.start()

        # Initial inventory rendering.
        self.refresh_inventory()

    # ==================================================
    # MESSAGE EVENTS
    # ==================================================

    def _on_message(self, peer, message):

        if not isinstance(message, dict):
            return

        message_type = message.get("type", "")

        # Only hardware-related events trigger inventory sync.
        if message_type in (
            "hardware_inventory",
            "hardware_discovery",
            "hardware_changed",
        ):
            self.refresh_inventory()

    def _on_connection_changed(self, *_):
        self.refresh_inventory()

    # ==================================================
    # TREE ITEM HELPERS
    # ==================================================

    def _get_item_key(self, item):

        return item.data(
            0,
            self.ITEM_KEY_ROLE
        )

    def _find_child(self, parent, key):

        for index in range(parent.childCount()):

            child = parent.child(index)

            if self._get_item_key(child) == key:
                return child

        return None

    def _create_or_update_item(
        self,
        parent,
        key,
        texts
    ):

        item = self._find_child(parent, key)

        if item is None:

            item = QTreeWidgetItem(texts)

            item.setData(
                0,
                self.ITEM_KEY_ROLE,
                key
            )

            parent.addChild(item)

        else:

            for column, value in enumerate(texts):

                if item.text(column) != str(value):
                    item.setText(column, str(value))

        self._items[key] = item

        return item

    def _create_or_update_root(
        self,
        key,
        texts
    ):

        item = self._items.get(key)

        if item is None or item.treeWidget() is not self.tree:

            item = QTreeWidgetItem(texts)

            item.setData(
                0,
                self.ITEM_KEY_ROLE,
                key
            )

            self.tree.addTopLevelItem(item)

        else:

            for column, value in enumerate(texts):

                if item.text(column) != str(value):
                    item.setText(column, str(value))

        self._items[key] = item

        return item

    def _sync_children(
        self,
        parent,
        desired_keys
    ):

        desired_keys = set(desired_keys)

        # Remove only obsolete children.
        # Existing nodes remain untouched.
        for index in reversed(range(parent.childCount())):

            child = parent.child(index)

            key = self._get_item_key(child)

            if key not in desired_keys:

                self._remove_item_cache(child)

                parent.removeChild(child)

    def _remove_item_cache(self, item):

        key = self._get_item_key(item)

        if key:
            self._items.pop(key, None)

        for index in range(item.childCount()):

            self._remove_item_cache(
                item.child(index)
            )

    # ==================================================
    # INVENTORY UPDATE
    # ==================================================

    def refresh_inventory(self):

        devices = sorted(
            self.app.devices.all_devices(),
            key=lambda device: (
                int(device.slave_id)
                if str(device.slave_id).isdigit()
                else 9999
            )
        )

        desired_root_keys = []

        for dev in devices:

            slave_key = f"slave:{dev.slave_id}"

            desired_root_keys.append(slave_key)

            slave_item = self._create_or_update_root(
                slave_key,
                [
                    f"Slave {dev.slave_id}",
                    dev.peer,
                    "Controller",
                    dev.status,
                ]
            )

            inventory = dev.hardware_inventory or {}

            hardware_devices = inventory.get(
                "devices",
                []
            )

            desired_bus_keys = []

            bus_groups = {}

            for hardware in hardware_devices:

                interface = hardware.get(
                    "interface",
                    "Hardware"
                )

                bus_groups.setdefault(
                    interface,
                    []
                ).append(hardware)

            for bus_name, modules in bus_groups.items():

                bus_key = (
                    f"{slave_key}:bus:{bus_name}"
                )

                desired_bus_keys.append(bus_key)

                bus_item = self._create_or_update_item(
                    slave_item,
                    bus_key,
                    [
                        bus_name,
                        "",
                        "BUS",
                        "Available",
                    ]
                )

                desired_module_keys = []

                for module in modules:

                    address = str(
                        module.get("address", "-")
                    )

                    device_type = module.get(
                        "device_type",
                        "Unknown"
                    )

                    module_key = (
                        f"{bus_key}:module:{device_type}:{address}"
                    )

                    desired_module_keys.append(
                        module_key
                    )

                    module_item = self._create_or_update_item(
                        bus_item,
                        module_key,
                        [
                            device_type,
                            address,
                            module.get("profile", "-"),
                            module.get("status", "Detected"),
                        ]
                    )

                    desired_channel_keys = []

                    for channel in module.get(
                        "channels",
                        []
                    ):

                        channel_name = channel.get(
                            "name",
                            "Channel"
                        )

                        channel_key = (
                            f"{module_key}:channel:{channel_name}"
                        )

                        desired_channel_keys.append(
                            channel_key
                        )

                        self._create_or_update_item(
                            module_item,
                            channel_key,
                            [
                                channel_name,
                                channel.get(
                                    "absolute_address",
                                    "-"
                                ),
                                channel.get(
                                    "direction",
                                    "-"
                                ),
                                channel.get(
                                    "status",
                                    "Available"
                                ),
                            ]
                        )

                    self._sync_children(
                        module_item,
                        desired_channel_keys
                    )

                self._sync_children(
                    bus_item,
                    desired_module_keys
                )

            # Remove obsolete buses only.
            self._sync_children(
                slave_item,
                desired_bus_keys
            )

            if not hardware_devices:

                waiting_key = (
                    f"{slave_key}:waiting"
                )

                waiting_item = self._create_or_update_item(
                    slave_item,
                    waiting_key,
                    [
                        "Waiting for hardware inventory",
                        "-",
                        "-",
                        "Not reported",
                    ]
                )

                self._sync_children(
                    slave_item,
                    [waiting_key]
                )

        # Remove disconnected/obsolete Slave entries.
        for index in reversed(
            range(self.tree.topLevelItemCount())
        ):

            item = self.tree.topLevelItem(index)

            key = self._get_item_key(item)

            if key not in desired_root_keys:

                self._remove_item_cache(item)

                self.tree.takeTopLevelItem(index)

    # ==================================================
    # STATUS UPDATE ONLY
    # ==================================================

    def refresh_status_only(self):

        """
        Update status columns without rebuilding tree.
        Does not affect expanded state or scroll position.
        """

        devices = self.app.devices.all_devices()

        for dev in devices:

            slave_key = f"slave:{dev.slave_id}"

            item = self._items.get(slave_key)

            if item is not None:

                item.setText(3, dev.status)

                item.setText(1, dev.peer)

    # ==================================================
    # CLEANUP
    # ==================================================

    def closeEvent(self, event):

        self.status_timer.stop()

        super().closeEvent(event)
