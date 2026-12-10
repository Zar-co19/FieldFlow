"""Device registry keyed primarily by FieldFlow Slave ID.

A TCP peer (IP:port) is a connection instance, not a device identity.
The same Slave therefore keeps one registry row across reconnects even when
its ephemeral TCP source port changes.
"""

from dataclasses import dataclass, field
from datetime import datetime
import time
from typing import Optional


HEARTBEAT_TIMEOUT_SECONDS = 15


def current_time() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _normalise_slave_id(value) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"unknown", "none", "null", "-"}:
        return None
    return text


@dataclass
class Device:
    peer: str
    connected_at: str = field(default_factory=current_time)
    last_seen: str = "-"
    last_seen_monotonic: float = field(default_factory=time.monotonic)
    slave_id: str = "Unknown"
    slave_uid: str = "-"
    firmware: str = "-"
    device_type: str = "-"
    status: str = "Online"
    last_message: str = "-"
    hardware_inventory: dict = field(default_factory=dict)


class DeviceRegistry:
    """One logical registry entry per Slave ID.

    UID is a fallback identity only when a message has no usable Slave ID.
    Peer addresses are tracked separately and never define a known device's
    long-term identity.
    """

    def __init__(self):
        self.devices: dict[str, Device] = {}
        self._peer_to_key: dict[str, str] = {}
        self._key_to_peers: dict[str, set[str]] = {}

    @staticmethod
    def _identity_key(message: dict, peer: str) -> str:
        slave_id = _normalise_slave_id(message.get("slave_id"))
        if slave_id is not None:
            return f"slave_id:{slave_id}"

        uid = message.get("slave_uid")
        if uid is not None and str(uid).strip() and str(uid).strip() != "-":
            return f"uid:{str(uid).strip()}"

        return f"peer:{peer}"

    def _attach_peer(self, peer: str, key: str) -> None:
        old_key = self._peer_to_key.get(peer)
        if old_key == key:
            self._key_to_peers.setdefault(key, set()).add(peer)
            return

        if old_key is not None:
            peers = self._key_to_peers.get(old_key)
            if peers is not None:
                peers.discard(peer)
                if not peers:
                    self._key_to_peers.pop(old_key, None)

        self._peer_to_key[peer] = key
        self._key_to_peers.setdefault(key, set()).add(peer)

    def connected(self, peer: str) -> None:
        """Register a TCP connection provisionally; identity arrives in HELLO."""
        key = self._peer_to_key.get(peer)
        if key is None:
            key = f"peer:{peer}"
            self._peer_to_key[peer] = key
            self._key_to_peers.setdefault(key, set()).add(peer)

        device = self.devices.get(key)
        if device is None:
            device = Device(peer=peer)
            self.devices[key] = device
        device.peer = peer
        device.status = "Online"
        device.last_seen = current_time()
        device.last_seen_monotonic = time.monotonic()

    def disconnected(self, peer: str) -> None:
        key = self._peer_to_key.pop(peer, None)
        if key is None:
            return

        peers = self._key_to_peers.get(key)
        if peers is not None:
            peers.discard(peer)
            if peers:
                # Another active TCP connection still represents this Slave.
                device = self.devices.get(key)
                if device is not None:
                    device.peer = sorted(peers)[-1]
                return
            self._key_to_peers.pop(key, None)

        device = self.devices.get(key)
        if device is not None:
            device.status = "Offline"

    def update(self, peer: str, message: dict) -> None:
        if not isinstance(message, dict):
            return

        if peer not in self._peer_to_key:
            self.connected(peer)

        old_key = self._peer_to_key.get(peer, f"peer:{peer}")
        target_key = self._identity_key(message, peer)
        old_device = self.devices.get(old_key)
        target_device = self.devices.get(target_key)

        if target_key != old_key:
            if target_device is None:
                # First identity announcement, or a Slave ID change on the
                # same TCP connection: move the existing row instead of
                # creating a second logical device.
                device = old_device or Device(peer=peer)
                self.devices.pop(old_key, None)
                self.devices[target_key] = device
            elif old_device is not None and old_key.startswith("peer:"):
                # Reconnect from a new ephemeral TCP port: discard the
                # provisional peer row and reuse the existing Slave-ID row.
                self.devices.pop(old_key, None)
                device = target_device
            elif old_device is not None and old_key != target_key:
                # A live identity collision must not silently merge two
                # physical devices. Preserve a visible conflict entry.
                old_peers = self._key_to_peers.get(old_key, set())
                target_peers = self._key_to_peers.get(target_key, set())
                if target_peers and peer not in target_peers:
                    old_device.status = "ID CONFLICT"
                    old_device.last_seen = current_time()
                    old_device.last_seen_monotonic = time.monotonic()
                    old_device.last_message = "duplicate_slave_id"
                    self._attach_peer(peer, old_key)
                    return
                self.devices.pop(old_key, None)
                device = target_device
            else:
                device = target_device or Device(peer=peer)
                self.devices.setdefault(target_key, device)

            self._attach_peer(peer, target_key)
        else:
            device = target_device or old_device
            if device is None:
                device = Device(peer=peer)
                self.devices[target_key] = device
            self._attach_peer(peer, target_key)

        device = self.devices.get(target_key, device)
        device.peer = peer
        device.status = "Online"
        device.last_seen = current_time()
        device.last_seen_monotonic = time.monotonic()
        device.last_message = str(message.get("type", "unknown"))

        slave_id = _normalise_slave_id(message.get("slave_id"))
        if slave_id is not None:
            device.slave_id = slave_id
        if "slave_uid" in message and str(message["slave_uid"]).strip():
            device.slave_uid = str(message["slave_uid"])
        if "device_type" in message:
            device.device_type = str(message["device_type"])
        if "fw" in message:
            device.firmware = str(message["fw"])
        if message.get("type") == "hardware_inventory":
            device.hardware_inventory = message

    def check_timeouts(self, timeout: float = HEARTBEAT_TIMEOUT_SECONDS) -> bool:
        now = time.monotonic()
        changed = False
        for key, device in self.devices.items():
            if device.status != "Online":
                continue
            # A live TCP socket does not prove that the Slave is alive.
            # Ethernet link loss can leave a TCP connection half-open, so
            # liveness is determined by the last valid application message.
            if now - device.last_seen_monotonic >= timeout:
                device.status = "Offline"
                changed = True
        return changed

    def online_count(self) -> int:
        return sum(1 for device in self.devices.values() if device.status == "Online")

    def all_devices(self) -> list[Device]:
        return list(self.devices.values())

    def get_by_slave_id(self, slave_id):
        """Resolve the active TCP peer for a logical Slave ID."""
        wanted = _normalise_slave_id(slave_id)
        if wanted is None:
            return None
        for device in self.devices.values():
            if device.slave_id == wanted and device.status == "Online":
                return device
        return None
