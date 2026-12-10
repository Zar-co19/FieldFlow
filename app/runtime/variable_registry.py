
from collections import defaultdict, deque
from datetime import datetime


class VariableRegistry:
    def __init__(self):
        # Menyimpan nilai terbaru setiap variabel.
        # Struktur ini dipertahankan agar kompatibel dengan v0.1.
        self.values = {}

        # Menyimpan maksimal 1000 sampel terbaru per variabel.
        # Digunakan sebagai sumber data grafik realtime.
        self.history = defaultdict(lambda: deque(maxlen=1000))

    def update_etl(self, peer, message):
        if not isinstance(message, dict) or message.get("type") != "etl_data":
            return []

        instance = str(message.get("instance_id", "unknown"))
        sensor_type = str(message.get("sensor_type", "unknown"))
        payload = message.get("payload", {})

        if not isinstance(payload, dict):
            payload = {"value": payload}

        changed = []

        for key, value in payload.items():
            name = f"{instance}.{key}"
            now = datetime.now()

            # Pertahankan struktur nilai terbaru yang digunakan v0.1.
            self.values[name] = {
                "name": name,
                "value": value,
                "instance_id": instance,
                "sensor_type": sensor_type,
                "source": peer,
                "timestamp": now.strftime("%H:%M:%S"),
                "quality": "Good",
            }

            # Tambahkan sampel ke histori tanpa mengubah nilai terbaru.
            self.history[name].append({
                "timestamp": now,
                "value": value,
            })

            changed.append(name)

        return changed

    def get_history(self, variable_name, limit=50):
        """Mengambil sampel histori terbaru untuk satu variabel."""
        if limit <= 0:
            return []

        samples = self.history.get(variable_name, ())
        return list(samples)[-limit:]
