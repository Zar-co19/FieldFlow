
from collections import deque
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QPushButton,
    QLabel,
    QComboBox,
    QHeaderView,
    QAbstractItemView,
)

from app.ui.components.common import make_panel


class TrendChart(QWidget):
    """Grafik realtime Qt tanpa dependency tambahan."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(270)
        self.setMinimumWidth(300)
        self.samples = []
        self.setStyleSheet("background-color: #071729;")

    def set_samples(self, samples):
        self.samples = list(samples)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect()
        painter.fillRect(rect, QColor("#071729"))

        left, right, top, bottom = 65, 18, 24, 42
        plot = rect.adjusted(left, top, -right, -bottom)

        if plot.width() <= 0 or plot.height() <= 0:
            painter.end()
            return

        painter.setFont(QFont("Segoe UI", 9))
        painter.setPen(QColor("#7898B7"))

        painter.drawText(
            12, 20, "VALUE TREND"
        )

        if not self.samples:
            painter.drawText(
                plot,
                Qt.AlignmentFlag.AlignCenter,
                "Menunggu data historis variabel..."
            )
            painter.end()
            return

        values = []
        for sample in self.samples:
            try:
                value = sample.get("value")
                if isinstance(value, bool):
                    continue
                if isinstance(value, (int, float)):
                    values.append(float(value))
                elif isinstance(value, str):
                    values.append(float(value))
            except (TypeError, ValueError, AttributeError):
                continue

        if not values:
            painter.drawText(
                plot,
                Qt.AlignmentFlag.AlignCenter,
                "Variabel ini bukan data numerik"
            )
            painter.end()
            return

        vmin = min(values)
        vmax = max(values)

        # Tambahkan ruang di sekitar nilai agar grafik tidak menempel
        # pada batas atas/bawah.
        if vmax == vmin:
            padding = max(abs(vmax) * 0.05, 1.0)
        else:
            padding = (vmax - vmin) * 0.12

        low = vmin - padding
        high = vmax + padding
        span = high - low

        # Grid horizontal dan label sumbu Y.
        for i in range(5):
            fraction = i / 4
            y = plot.bottom() - int(fraction * plot.height())
            value = low + fraction * span

            painter.setPen(QPen(QColor("#18344D"), 1))
            painter.drawLine(plot.left(), y, plot.right(), y)

            painter.setPen(QColor("#7898B7"))
            painter.drawText(
                4,
                y - 8,
                left - 12,
                18,
                Qt.AlignmentFlag.AlignRight
                | Qt.AlignmentFlag.AlignVCenter,
                f"{value:.3g}",
            )

        # Grid vertikal.
        for i in range(5):
            x = plot.left() + int(i * plot.width() / 4)
            painter.setPen(QPen(QColor("#132D45"), 1))
            painter.drawLine(x, plot.top(), x, plot.bottom())

        # Ambil hanya sampel numerik yang bisa digambar.
        count = len(values)
        points = []

        for i, value in enumerate(values):
            x = plot.left() + (
                int(i * plot.width() / max(count - 1, 1))
            )
            y = plot.bottom() - int(
                ((value - low) / span) * plot.height()
            )
            points.append((x, y))

        # Garis tren.
        painter.setPen(
            QPen(
                QColor("#00C8FF"),
                2,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )

        for i in range(1, len(points)):
            painter.drawLine(
                points[i - 1][0],
                points[i - 1][1],
                points[i][0],
                points[i][1],
            )

        # Titik data terbaru.
        x, y = points[-1]
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#00C8FF"))
        painter.drawEllipse(x - 4, y - 4, 8, 8)

        painter.setPen(QColor("#A9C8E5"))
        painter.drawText(
            plot.left(),
            rect.height() - 12,
            "Oldest",
        )
        painter.drawText(
            plot.right() - 48,
            rect.height() - 12,
            "Latest",
        )

        painter.end()


class VariablesPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.selected_name = None
        self.last_signature = None

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)

        panel, layout = make_panel(
            "Runtime Variables",
            "Live values, per-variable details and realtime trends",
        )
        root.addWidget(panel)

        # Toolbar.
        toolbar = QHBoxLayout()

        self.status_label = QLabel("Monitoring siap")
        self.status_label.setObjectName("Muted")
        toolbar.addWidget(self.status_label)

        toolbar.addStretch()

        self.point_selector = QComboBox()
        self.point_selector.addItem("50 points", 50)
        self.point_selector.addItem("100 points", 100)
        self.point_selector.addItem("250 points", 250)
        self.point_selector.setCurrentIndex(0)
        self.point_selector.currentIndexChanged.connect(
            self.refresh_details
        )
        toolbar.addWidget(QLabel("Trend window"))
        toolbar.addWidget(self.point_selector)

        refresh_button = QPushButton("Refresh")
        refresh_button.clicked.connect(self.refresh)
        toolbar.addWidget(refresh_button)

        layout.addLayout(toolbar)

        # Pembagian kiri: tabel variabel. Kanan: detail dan grafik.
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Tabel variabel.
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            "Variable",
            "Value",
            "Sensor Type",
            "Instance",
            "Source",
            "Timestamp",
        ])
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.itemSelectionChanged.connect(
            self.on_selection_changed
        )
        splitter.addWidget(self.table)

        # Detail variabel.
        detail = QWidget()
        detail_layout = QVBoxLayout(detail)
        detail_layout.setContentsMargins(8, 0, 0, 0)
        detail_layout.setSpacing(10)

        self.detail_title = QLabel("Pilih variabel")
        self.detail_title.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        detail_layout.addWidget(self.detail_title)

        self.detail_value = QLabel("--")
        self.detail_value.setFont(QFont("Segoe UI", 25, QFont.Weight.Bold))
        self.detail_value.setStyleSheet("color: #00C8FF;")
        detail_layout.addWidget(self.detail_value)

        self.detail_meta = QLabel(
            "Pilih satu baris pada tabel untuk melihat detail."
        )
        self.detail_meta.setWordWrap(True)
        self.detail_meta.setObjectName("Muted")
        detail_layout.addWidget(self.detail_meta)

        # Statistik.
        stats = QGridLayout()
        stats.setHorizontalSpacing(12)
        stats.setVerticalSpacing(8)

        self.minimum_label = QLabel("--")
        self.maximum_label = QLabel("--")
        self.average_label = QLabel("--")
        self.quality_label = QLabel("--")

        for col, (title, label) in enumerate([
            ("MIN", self.minimum_label),
            ("MAX", self.maximum_label),
            ("AVERAGE", self.average_label),
            ("QUALITY", self.quality_label),
        ]):
            title_label = QLabel(title)
            title_label.setObjectName("Muted")
            stats.addWidget(title_label, 0, col)
            stats.addWidget(label, 1, col)

        detail_layout.addLayout(stats)

        self.chart = TrendChart()
        detail_layout.addWidget(self.chart, 1)

        self.chart_info = QLabel("Refresh otomatis aktif")
        self.chart_info.setObjectName("Muted")
        detail_layout.addWidget(self.chart_info)

        splitter.addWidget(detail)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 4)
        layout.addWidget(splitter, 1)

        # Penting: MainWindow v0.1 sudah memanggil update_etl().
        # Di halaman ini kita hanya refresh tampilan untuk mencegah
        # satu paket ETL dicatat dua kali.
        app.protocol.client_disconnected.connect(
            lambda *_: self.refresh()
        )

        # Timer UI terpisah dari penerimaan data TCP.
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()

        self.refresh()

    def on_selection_changed(self):
        row = self.table.currentRow()

        if row < 0:
            return

        item = self.table.item(row, 0)
        if item is None:
            return

        self.selected_name = item.text()
        self.last_signature = None
        self.refresh_details()

    def refresh(self):
        variables = self.app.variables.values
        names = list(variables.keys())

        # Pertahankan pilihan variabel saat tabel diperbarui.
        if self.selected_name not in variables:
            self.selected_name = names[0] if names else None

        self.table.blockSignals(True)
        self.table.setRowCount(len(names))

        for row, name in enumerate(names):
            data = variables[name]
            vals = [
                data.get("name", name),
                data.get("value", ""),
                data.get("sensor_type", ""),
                data.get("instance_id", ""),
                data.get("source", ""),
                data.get("timestamp", ""),
            ]

            for col, value in enumerate(vals):
                item = QTableWidgetItem(str(value))
                if col == 0:
                    item.setData(
                        Qt.ItemDataRole.UserRole, name
                    )
                self.table.setItem(row, col, item)

            if name == self.selected_name:
                self.table.selectRow(row)

        self.table.blockSignals(False)

        self.status_label.setText(
            f"{len(names)} variables • Auto-refresh 500 ms"
        )

        self.refresh_details()

    def refresh_details(self, *_):
        name = self.selected_name
        variables = self.app.variables.values

        if not name or name not in variables:
            self.detail_title.setText("Pilih variabel")
            self.detail_value.setText("--")
            self.detail_meta.setText(
                "Belum ada variabel runtime."
            )
            self.minimum_label.setText("--")
            self.maximum_label.setText("--")
            self.average_label.setText("--")
            self.quality_label.setText("--")
            self.chart.set_samples([])
            self.chart_info.setText(
                "Grafik akan muncul setelah data diterima."
            )
            return

        data = variables[name]
        self.detail_title.setText(name)
        self.detail_value.setText(str(data.get("value", "--")))

        self.detail_meta.setText(
            f"Sensor: {data.get('sensor_type', '-')}\n"
            f"Instance: {data.get('instance_id', '-')}\n"
            f"Source: {data.get('source', '-')}\n"
            f"Last update: {data.get('timestamp', '-')}"
        )
        self.quality_label.setText(
            str(data.get("quality", "Unknown"))
        )

        try:
            limit = int(self.point_selector.currentData() or 50)
        except (TypeError, ValueError):
            limit = 50

        history = getattr(self.app.variables, "history", {})
        samples = list(history.get(name, []))[-limit:]

        # Fallback jika registry lama belum memiliki histori.
        if not samples:
            current = data.get("value")
            if isinstance(current, (int, float)) and not isinstance(
                current, bool
            ):
                samples = [{
                    "timestamp": datetime.now(),
                    "value": current,
                }]

        numeric_values = []
        for sample in samples:
            try:
                value = sample.get("value")
                if isinstance(value, bool):
                    continue
                if isinstance(value, (int, float)):
                    numeric_values.append(float(value))
                elif isinstance(value, str):
                    numeric_values.append(float(value))
            except (TypeError, ValueError, AttributeError):
                continue

        if numeric_values:
            self.minimum_label.setText(
                f"{min(numeric_values):.4g}"
            )
            self.maximum_label.setText(
                f"{max(numeric_values):.4g}"
            )
            self.average_label.setText(
                f"{sum(numeric_values) / len(numeric_values):.4g}"
            )
        else:
            self.minimum_label.setText("--")
            self.maximum_label.setText("--")
            self.average_label.setText("--")

        signature = (
            name,
            len(samples),
            samples[-1].get("value") if samples else None,
            limit,
        )

        if signature != self.last_signature:
            self.chart.set_samples(samples)
            self.last_signature = signature

        self.chart_info.setText(
            f"Showing {len(samples)} samples • "
            f"Window: {limit} points • Auto-refresh 500 ms"
        )
