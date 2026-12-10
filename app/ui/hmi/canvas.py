
import uuid
import math

from PySide6.QtCore import Qt, QRectF, QPointF, Signal
from PySide6.QtGui import (
    QColor,
    QBrush,
    QPen,
    QPainter,
    QFont,
    QPainterPath,
    QLinearGradient,
)
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QGraphicsView,
    QGraphicsScene,
    QGraphicsObject,
    QGraphicsItem,
)


# ==========================================================
# FIELD FLOW HMI WIDGET ITEM
# ==========================================================

class HMIWidgetItem(QGraphicsObject):
    """
    Representasi komponen HMI pada canvas FieldFlow.

    Mendukung:
    - Instrumentation
    - Process equipment
    - Piping
    - Control
    - Visualization

    Live data:
        properties["live_value"]
        properties["quality"]
        properties["unit"]

    Data project:
        to_dict()
    """

    def __init__(
        self,
        widget_type="numeric",
        name=None,
        width=150,
        height=90,
        properties=None,
    ):
        super().__init__()

        self.widget_id = str(uuid.uuid4())[:8]
        self.widget_type = str(widget_type).lower()

        self.widget_name = name or (
            f"{self.widget_type.title()}_{self.widget_id}"
        )

        self.widget_width = max(40, float(width))
        self.widget_height = max(35, float(height))

        self.properties = properties.copy() if properties else {}
        if self.widget_type in {"input", "numeric_input"}:
            self.properties.setdefault("min", 0)
            self.properties.setdefault("max", 60000)
            self.properties.setdefault("unit", "")
            self.properties.setdefault("input_mode", "auto")
            self.properties.setdefault("decimals", 2)
        if self.widget_type == "pilot_lamp":
            self.properties.setdefault("on_color", "#20D68A")
            self.properties.setdefault("off_color", "#647789")
            self.properties.setdefault("unknown_color", "#7898B7")

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )

        self.setAcceptHoverEvents(True)
        self.setZValue(1)

    # ======================================================
    # GEOMETRY
    # ======================================================

    def boundingRect(self):
        return QRectF(
            0,
            0,
            self.widget_width,
            self.widget_height,
        )

    def set_widget_size(self, width, height):
        self.prepareGeometryChange()

        self.widget_width = max(40, float(width))
        self.widget_height = max(35, float(height))

        self.update()

    # ======================================================
    # VALUE HELPERS
    # ======================================================

    def _numeric_value(self, value):
        if value is None:
            return None

        try:
            return float(value)
        except (ValueError, TypeError):
            return None

    def _is_active(self, value):
        if value is None:
            return False

        if isinstance(value, str):
            return value.strip().lower() in (
                "on",
                "true",
                "high",
                "1",
                "active",
                "running",
                "open",
            )

        try:
            return float(value) > 0
        except (ValueError, TypeError):
            return bool(value)

    def _ratio(self, value):
        minimum = self._numeric_value(
            self.properties.get("min", 0)
        )
        maximum = self._numeric_value(
            self.properties.get("max", 100)
        )

        if minimum is None:
            minimum = 0

        if maximum is None or maximum <= minimum:
            maximum = minimum + 1

        if value is None:
            return 0.0

        return max(
            0.0,
            min(
                1.0,
                (value - minimum) / (maximum - minimum),
            ),
        )

    def _display_value(self, value):
        if value is None:
            return "--"

        number = self._numeric_value(value)

        if number is not None:
            decimals = int(
                self.properties.get("decimals", 1)
            )
            decimals = max(0, min(decimals, 4))
            return f"{number:.{decimals}f}"

        return str(value)

    # ======================================================
    # PAINTER HELPERS
    # ======================================================

    def _draw_text(
        self,
        painter,
        rect,
        text,
        color="#DCEBFA",
        size=9,
        bold=False,
        alignment=Qt.AlignmentFlag.AlignCenter,
    ):
        painter.setPen(QColor(color))

        weight = (
            QFont.Weight.Bold
            if bold
            else QFont.Weight.Normal
        )

        painter.setFont(
            QFont("Segoe UI", size, weight)
        )

        painter.drawText(
            rect,
            alignment,
            str(text),
        )

    def _draw_equipment_background(self, painter):
        rect = self.boundingRect()

        painter.setPen(
            QPen(QColor("#24465F"), 1.0)
        )

        painter.setBrush(
            QColor("#0B2033")
        )

        painter.drawRoundedRect(
            rect,
            7,
            7,
        )

        # Header separator
        painter.setPen(
            QPen(QColor("#24465F"), 0.8)
        )

        painter.drawLine(
            QPointF(6, 25),
            QPointF(self.widget_width - 6, 25),
        )

        self._draw_text(
            painter,
            QRectF(
                7,
                4,
                self.widget_width - 14,
                19,
            ),
            self.widget_name,
            "#B8D9EF",
            9,
            True,
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
        )

    def _draw_selection(self, painter):
        if not self.isSelected():
            return

        painter.setBrush(Qt.BrushStyle.NoBrush)

        painter.setPen(
            QPen(
                QColor("#00D5FF"),
                2,
                Qt.PenStyle.DashLine,
            )
        )

        painter.drawRoundedRect(
            self.boundingRect().adjusted(1, 1, -1, -1),
            6,
            6,
        )

        # Selection marker
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#00D5FF"))

        painter.drawRect(
            QRectF(
                self.widget_width - 7,
                self.widget_height - 7,
                7,
                7,
            )
        )

    def _draw_quality_indicator(self, painter):
        quality = self.properties.get(
            "quality",
            "Unknown",
        )

        if quality == "Good":
            color = "#20D68A"
        elif quality == "Unknown":
            color = "#7898B7"
        else:
            color = "#F0A43A"

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))

        painter.drawEllipse(
            QRectF(
                self.widget_width - 13,
                9,
                6,
                6,
            )
        )

    # ======================================================
    # MAIN PAINT
    # ======================================================

    def paint(self, painter, option, widget=None):
        painter.save()

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        painter.setRenderHint(
            QPainter.RenderHint.TextAntialiasing
        )

        if self.widget_type in (
            "tank",
            "pipe",
            "valve",
            "pump",
            "motor",
            "conveyor",
        ):
            self._draw_equipment_background(painter)

        else:
            self._draw_standard_background(painter)

        # Process equipment
        renderers = {
            "tank": self._draw_tank,
            "pipe": self._draw_pipe,
            "valve": self._draw_valve,
            "pump": self._draw_pump,
            "motor": self._draw_motor,
            "conveyor": self._draw_conveyor,
            "transmitter": self._draw_transmitter,
            "thermometer": self._draw_thermometer,
            "gauge": self._draw_gauge,
            "numeric": self._draw_numeric,
            "bar": self._draw_bar,
            "indicator": self._draw_indicator,
            "pilot_lamp": self._draw_pilot_lamp,
            "switch": self._draw_switch,
            "button": self._draw_button,
            "input": self._draw_input,
            "numeric_input": self._draw_input,
            "label": self._draw_label,
            "trend": self._draw_trend,
            "chart": self._draw_chart,
            "image": self._draw_image,
        }

        renderer = renderers.get(self.widget_type)

        if renderer:
            renderer(painter)

        else:
            self._draw_generic(painter)

        if self.widget_type not in (
            "tank",
            "pipe",
            "valve",
            "pump",
            "motor",
            "conveyor",
        ):
            self._draw_quality_indicator(painter)

        self._draw_selection(painter)

        painter.restore()

    # ======================================================
    # STANDARD WIDGET BACKGROUND
    # ======================================================

    def _draw_standard_background(self, painter):
        colors = {
            "gauge": "#102D45",
            "numeric": "#10283D",
            "indicator": "#102D35",
            "pilot_lamp": "#102D35",
            "bar": "#10283D",
            "thermometer": "#102D45",
            "transmitter": "#102D45",
            "switch": "#102D3D",
            "button": "#123B56",
            "input": "#10283D",
            "numeric_input": "#10283D",
            "label": "#10283D",
            "trend": "#10283D",
            "chart": "#10283D",
            "image": "#10283D",
        }

        fill = QColor(
            self.properties.get(
                "fill_color",
                colors.get(self.widget_type, "#10283D"),
            )
        )

        border = (
            QColor("#00D5FF")
            if self.isSelected()
            else QColor("#315B78")
        )

        painter.setPen(
            QPen(border, 1.5)
        )

        painter.setBrush(fill)

        painter.drawRoundedRect(
            self.boundingRect(),
            7,
            7,
        )

        self._draw_text(
            painter,
            QRectF(
                7,
                5,
                self.widget_width - 14,
                20,
            ),
            self.widget_name,
            "#B8D9EF",
            9,
            True,
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
        )

    # ======================================================
    # TANK WIDGET
    # ======================================================

    def _draw_tank(self, painter):
        w = self.widget_width
        h = self.widget_height

        live_value = self._numeric_value(
            self.properties.get("live_value")
        )

        ratio = self._ratio(live_value)

        tank_x = w * 0.30
        tank_y = 34
        tank_w = w * 0.40
        tank_h = h - 57

        if tank_h < 25:
            tank_h = 25

        tank_rect = QRectF(
            tank_x,
            tank_y,
            tank_w,
            tank_h,
        )

        # Tank shadow
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#061321"))

        painter.drawRoundedRect(
            tank_rect.translated(3, 3),
            tank_w * 0.12,
            tank_w * 0.12,
        )

        # Tank metallic gradient
        gradient = QLinearGradient(
            tank_rect.topLeft(),
            tank_rect.topRight(),
        )

        gradient.setColorAt(0.0, QColor("#5D7890"))
        gradient.setColorAt(0.18, QColor("#D7E4F0"))
        gradient.setColorAt(0.40, QColor("#819DB4"))
        gradient.setColorAt(0.70, QColor("#DCEAF4"))
        gradient.setColorAt(1.0, QColor("#526E85"))

        tank_path = QPainterPath()
        tank_path.addRoundedRect(
            tank_rect,
            tank_w * 0.12,
            tank_w * 0.12,
        )

        painter.setPen(
            QPen(QColor("#D2E3EF"), 1.3)
        )

        painter.setBrush(QBrush(gradient))
        painter.drawPath(tank_path)

        # Liquid clipped inside tank
        liquid_height = tank_h * ratio

        if live_value is not None and liquid_height > 0:
            liquid_rect = QRectF(
                tank_x + 2,
                tank_y + tank_h - liquid_height,
                tank_w - 4,
                liquid_height,
            )

            liquid_path = QPainterPath()
            liquid_path.addRect(liquid_rect)

            liquid_path = liquid_path.intersected(
                tank_path
            )

            liquid_gradient = QLinearGradient(
                liquid_rect.topLeft(),
                liquid_rect.bottomLeft(),
            )

            liquid_gradient.setColorAt(
                0.0,
                QColor(40, 200, 255, 220),
            )

            liquid_gradient.setColorAt(
                1.0,
                QColor(0, 102, 232, 245),
            )

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(liquid_gradient))
            painter.drawPath(liquid_path)

            # Liquid surface
            painter.setPen(
                QPen(QColor("#71E5FF"), 1.5)
            )

            surface_y = tank_y + tank_h - liquid_height

            painter.drawLine(
                QPointF(tank_x + 4, surface_y),
                QPointF(tank_x + tank_w - 4, surface_y),
            )

        # Tank highlights
        painter.setPen(
            QPen(QColor(255, 255, 255, 110), 2)
        )

        painter.drawLine(
            QPointF(tank_x + 7, tank_y + 8),
            QPointF(tank_x + 7, tank_y + tank_h - 8),
        )

        # Tank feet
        painter.setPen(
            QPen(QColor("#AFC5D6"), 3)
        )

        foot_y = tank_y + tank_h

        painter.drawLine(
            QPointF(tank_x + tank_w * 0.25, foot_y),
            QPointF(tank_x + tank_w * 0.25, foot_y + 8),
        )

        painter.drawLine(
            QPointF(tank_x + tank_w * 0.75, foot_y),
            QPointF(tank_x + tank_w * 0.75, foot_y + 8),
        )

        # Level value
        display = (
            f"{live_value:.1f} %"
            if live_value is not None
            else "-- %"
        )

        self._draw_text(
            painter,
            QRectF(3, h - 19, w - 6, 15),
            display,
            "#38D8FF",
            10,
            True,
        )

    # ======================================================
    # PIPE WIDGET
    # ======================================================

    def _draw_pipe(self, painter):
        w = self.widget_width
        h = self.widget_height

        orientation = self.properties.get(
            "orientation",
            "horizontal",
        )

        color = QColor(
            self.properties.get(
                "color",
                "#9FB7C9",
            )
        )

        pen = QPen(
            color,
            max(7, min(w, h) * 0.13),
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
        )

        painter.setPen(pen)

        if orientation == "vertical":
            x = w / 2

            painter.drawLine(
                QPointF(x, 34),
                QPointF(x, h - 12),
            )

            painter.setPen(
                QPen(QColor("#E4F2FA"), 1.2)
            )

            painter.drawLine(
                QPointF(x - 4, 35),
                QPointF(x - 4, h - 12),
            )

        else:
            y = h * 0.58

            painter.drawLine(
                QPointF(10, y),
                QPointF(w - 10, y),
            )

            painter.setPen(
                QPen(QColor("#E4F2FA"), 1.2)
            )

            painter.drawLine(
                QPointF(10, y - 4),
                QPointF(w - 10, y - 4),
            )

        # Pipe flow arrow
        if self.properties.get("show_flow", True):
            painter.setPen(
                QPen(QColor("#00D5FF"), 2)
            )

            painter.setBrush(QColor("#00D5FF"))

            if orientation == "vertical":
                cy = h * 0.60
                cx = w / 2

                points = [
                    QPointF(cx, cy + 7),
                    QPointF(cx - 5, cy),
                    QPointF(cx + 5, cy),
                ]

            else:
                cx = w * 0.65
                cy = h * 0.58

                points = [
                    QPointF(cx + 7, cy),
                    QPointF(cx, cy - 5),
                    QPointF(cx, cy + 5),
                ]

            from PySide6.QtGui import QPolygonF
            painter.drawPolygon(QPolygonF(points))

    # ======================================================
    # VALVE WIDGET
    # ======================================================

    def _draw_valve(self, painter):
        w = self.widget_width
        h = self.widget_height

        cx = w / 2
        cy = h * 0.59

        size = min(w * 0.23, h * 0.25)

        opened = self._is_active(
            self.properties.get("live_value")
        )

        valve_color = (
            QColor("#20D68A")
            if opened
            else QColor("#F0A43A")
        )

        # Pipe connection
        painter.setPen(
            QPen(QColor("#9DB5C7"), 5)
        )

        painter.drawLine(
            QPointF(5, cy),
            QPointF(w - 5, cy),
        )

        # Valve body
        from PySide6.QtGui import QPolygonF

        left = QPolygonF([
            QPointF(cx - size, cy - size),
            QPointF(cx, cy),
            QPointF(cx - size, cy + size),
        ])

        right = QPolygonF([
            QPointF(cx + size, cy - size),
            QPointF(cx, cy),
            QPointF(cx + size, cy + size),
        ])

        painter.setPen(
            QPen(QColor("#D5E4EE"), 1.5)
        )

        painter.setBrush(valve_color)
        painter.drawPolygon(left)
        painter.drawPolygon(right)

        # Stem
        painter.setPen(
            QPen(QColor("#B6CADA"), 3)
        )

        painter.drawLine(
            QPointF(cx, cy - size),
            QPointF(cx, cy - size - 10),
        )

        # Handwheel
        painter.setPen(
            QPen(QColor("#00D5FF"), 2)
        )

        painter.setBrush(Qt.BrushStyle.NoBrush)

        painter.drawEllipse(
            QRectF(
                cx - 8,
                cy - size - 26,
                16,
                16,
            )
        )

        self._draw_text(
            painter,
            QRectF(2, h - 20, w - 4, 14),
            "OPEN" if opened else "CLOSED",
            valve_color.name(),
            9,
            True,
        )

    # ======================================================
    # PUMP WIDGET
    # ======================================================

    def _draw_pump(self, painter):
        w = self.widget_width
        h = self.widget_height

        cx = w / 2
        cy = h * 0.57

        radius = min(w, h) * 0.22

        active = self._is_active(
            self.properties.get("live_value")
        )

        pump_color = (
            QColor("#20D68A")
            if active
            else QColor("#52738D")
        )

        # Pipe connections
        painter.setPen(
            QPen(QColor("#9EB6C8"), 4)
        )

        painter.drawLine(
            QPointF(4, cy),
            QPointF(cx - radius, cy),
        )

        painter.drawLine(
            QPointF(cx + radius, cy),
            QPointF(w - 4, cy),
        )

        # Pump body
        pump_gradient = QLinearGradient(
            cx - radius,
            cy - radius,
            cx + radius,
            cy + radius,
        )

        pump_gradient.setColorAt(
            0,
            QColor("#4EA5E8"),
        )

        pump_gradient.setColorAt(
            1,
            QColor("#073F91"),
        )

        painter.setPen(
            QPen(QColor("#9CCBEF"), 1.5)
        )

        painter.setBrush(QBrush(pump_gradient))

        painter.drawEllipse(
            QRectF(
                cx - radius,
                cy - radius,
                radius * 2,
                radius * 2,
            )
        )

        # Impeller
        painter.setPen(
            QPen(QColor("#D9F2FF"), 2)
        )

        painter.setBrush(Qt.BrushStyle.NoBrush)

        painter.drawEllipse(
            QRectF(
                cx - radius * 0.45,
                cy - radius * 0.45,
                radius * 0.9,
                radius * 0.9,
            )
        )

        painter.drawLine(
            QPointF(cx - radius * 0.55, cy),
            QPointF(cx + radius * 0.55, cy),
        )

        painter.drawLine(
            QPointF(cx, cy - radius * 0.55),
            QPointF(cx, cy + radius * 0.55),
        )

        # Base
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#8CA8BC"))

        painter.drawRoundedRect(
            QRectF(
                cx - radius * 0.85,
                cy + radius,
                radius * 1.7,
                6,
            ),
            2,
            2,
        )

        self._draw_text(
            painter,
            QRectF(2, h - 20, w - 4, 14),
            "RUNNING" if active else "STOPPED",
            pump_color.name(),
            9,
            True,
        )

    # ======================================================
    # MOTOR WIDGET
    # ======================================================

    def _draw_motor(self, painter):
        w = self.widget_width
        h = self.widget_height

        cx = w / 2
        cy = h * 0.56

        body_w = w * 0.55
        body_h = h * 0.36

        active = self._is_active(
            self.properties.get("live_value")
        )

        motor_color = (
            QColor("#20D68A")
            if active
            else QColor("#54738D")
        )

        body = QRectF(
            cx - body_w / 2,
            cy - body_h / 2,
            body_w,
            body_h,
        )

        gradient = QLinearGradient(
            body.topLeft(),
            body.bottomLeft(),
        )

        gradient.setColorAt(
            0,
            QColor("#B9CBD9"),
        )

        gradient.setColorAt(
            0.5,
            QColor("#577D9B"),
        )

        gradient.setColorAt(
            1,
            QColor("#294D6B"),
        )

        painter.setPen(
            QPen(QColor("#D4E3ED"), 1.5)
        )

        painter.setBrush(QBrush(gradient))

        painter.drawRoundedRect(
            body,
            8,
            8,
        )

        # Cooling fins
        painter.setPen(
            QPen(QColor("#294B65"), 2)
        )

        for i in range(1, 5):
            x = body.left() + i * body_w / 5

            painter.drawLine(
                QPointF(x, body.top() + 4),
                QPointF(x, body.bottom() - 4),
            )

        # Shaft
        painter.setPen(
            QPen(QColor("#D7E5EF"), 4)
        )

        painter.drawLine(
            QPointF(body.right(), cy),
            QPointF(w - 7, cy),
        )

        # Feet
        painter.setPen(
            QPen(QColor("#AFC3D2"), 3)
        )

        painter.drawLine(
            QPointF(body.left() + 10, body.bottom()),
            QPointF(body.left() + 10, body.bottom() + 6),
        )

        painter.drawLine(
            QPointF(body.right() - 10, body.bottom()),
            QPointF(body.right() - 10, body.bottom() + 6),
        )

        self._draw_text(
            painter,
            QRectF(2, h - 20, w - 4, 14),
            "RUNNING" if active else "STOPPED",
            motor_color.name(),
            9,
            True,
        )

    # ======================================================
    # CONVEYOR WIDGET
    # ======================================================

    def _draw_conveyor(self, painter):
        w = self.widget_width
        h = self.widget_height

        y = h * 0.58
        x1 = 12
        x2 = w - 12

        active = self._is_active(
            self.properties.get("live_value")
        )

        belt_color = (
            QColor("#20D68A")
            if active
            else QColor("#7793A8")
        )

        # Conveyor belt
        painter.setPen(
            QPen(QColor("#B3C7D6"), 3)
        )

        painter.drawLine(
            QPointF(x1, y - 8),
            QPointF(x2, y - 8),
        )

        painter.drawLine(
            QPointF(x1, y + 8),
            QPointF(x2, y + 8),
        )

        # Rollers
        painter.setPen(
            QPen(QColor("#91A9BA"), 2)
        )

        painter.setBrush(QColor("#294E69"))

        for x in (x1 + 6, x2 - 6):
            painter.drawEllipse(
                QRectF(x - 7, y - 7, 14, 14)
            )

        # Belt surface
        painter.setPen(
            QPen(belt_color, 3)
        )

        painter.drawLine(
            QPointF(x1 + 8, y),
            QPointF(x2 - 8, y),
        )

        # Support legs
        painter.setPen(
            QPen(QColor("#8FA8BA"), 3)
        )

        painter.drawLine(
            QPointF(w * 0.3, y + 8),
            QPointF(w * 0.3, h - 22),
        )

        painter.drawLine(
            QPointF(w * 0.7, y + 8),
            QPointF(w * 0.7, h - 22),
        )

        self._draw_text(
            painter,
            QRectF(2, h - 20, w - 4, 14),
            "RUNNING" if active else "STOPPED",
            belt_color.name(),
            9,
            True,
        )

    # ======================================================
    # TRANSMITTER
    # ======================================================

    def _draw_transmitter(self, painter):
        w = self.widget_width
        h = self.widget_height

        cx = w / 2
        cy = h * 0.58

        painter.setPen(
            QPen(QColor("#A9C1D2"), 2)
        )

        painter.drawLine(
            QPointF(cx, cy + 15),
            QPointF(cx, h - 12),
        )

        painter.setPen(
            QPen(QColor("#00BCEB"), 2)
        )

        painter.setBrush(QColor("#123D59"))

        painter.drawEllipse(
            QRectF(
                cx - 19,
                cy - 19,
                38,
                38,
            )
        )

        self._draw_text(
            painter,
            QRectF(
                cx - 17,
                cy - 9,
                34,
                18,
            ),
            "PT",
            "#E5F6FF",
            10,
            True,
        )

        value = self._display_value(
            self.properties.get("live_value")
        )

        unit = str(self.properties.get("unit", ""))

        self._draw_text(
            painter,
            QRectF(3, h - 20, w - 6, 14),
            f"{value} {unit}".strip(),
            "#00D5FF",
            9,
            True,
        )

    # ======================================================
    # THERMOMETER
    # ======================================================

    def _draw_thermometer(self, painter):
        w = self.widget_width
        h = self.widget_height

        value = self._numeric_value(
            self.properties.get("live_value")
        )

        ratio = self._ratio(value)

        cx = w * 0.5

        tube = QRectF(
            cx - 6,
            34,
            12,
            h * 0.42,
        )

        painter.setPen(
            QPen(QColor("#B8CEDD"), 1.5)
        )

        painter.setBrush(QColor("#183B55"))
        painter.drawRoundedRect(tube, 6, 6)

        fill_h = tube.height() * ratio

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FF6B59"))

        painter.drawRoundedRect(
            QRectF(
                tube.x() + 2,
                tube.bottom() - fill_h,
                tube.width() - 4,
                fill_h,
            ),
            4,
            4,
        )

        painter.drawEllipse(
            QRectF(
                cx - 10,
                tube.bottom() - 5,
                20,
                20,
            )
        )

        display = self._display_value(value)
        unit = str(self.properties.get("unit", "°C"))

        self._draw_text(
            painter,
            QRectF(2, h - 18, w - 4, 13),
            f"{display} {unit}".strip(),
            "#FF8A75",
            9,
            True,
        )

    # ======================================================
    # NUMERIC WIDGET
    # ======================================================

    def _draw_numeric(self, painter):
        value = self.properties.get("live_value")

        display = self._display_value(value)

        unit = str(
            self.properties.get("unit", "")
        )

        color = self.properties.get(
            "color",
            "#00D5FF",
        )

        if self.properties.get("show_value", True):
            self._draw_text(
                painter,
                QRectF(
                    5,
                    27,
                    self.widget_width - 10,
                    self.widget_height * 0.45,
                ),
                display,
                color,
                18,
                True,
            )

        if unit and self.properties.get("show_unit", True):
            self._draw_text(
                painter,
                QRectF(
                    5,
                    self.widget_height - 27,
                    self.widget_width - 10,
                    15,
                ),
                unit,
                "#8CAFC8",
                9,
            )

    # ======================================================
    # GAUGE WIDGET
    # ======================================================

    def _draw_gauge(self, painter):
        w = self.widget_width
        h = self.widget_height

        value = self._numeric_value(
            self.properties.get("live_value")
        )

        ratio = self._ratio(value)

        rect = QRectF(
            w * 0.19,
            h * 0.30,
            w * 0.62,
            h * 0.60,
        )

        painter.setPen(
            QPen(
                QColor("#315B78"),
                7,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )

        painter.drawArc(
            rect,
            225 * 16,
            -270 * 16,
        )

        if value is not None:
            painter.setPen(
                QPen(
                    QColor("#00D5FF"),
                    7,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )

            painter.drawArc(
                rect,
                225 * 16,
                int(-270 * 16 * ratio),
            )

        self._draw_text(
            painter,
            QRectF(5, h * 0.47, w - 10, 24),
            self._display_value(value),
            "#00D5FF",
            14,
            True,
        )

        unit = str(self.properties.get("unit", ""))

        self._draw_text(
            painter,
            QRectF(5, h - 22, w - 10, 13),
            unit,
            "#8CAFC8",
            8,
        )

    # ======================================================
    # BAR WIDGET
    # ======================================================

    def _draw_bar(self, painter):
        w = self.widget_width
        h = self.widget_height

        value = self._numeric_value(
            self.properties.get("live_value")
        )

        ratio = self._ratio(value)

        display = (
            f"{ratio * 100:.1f}%"
            if value is not None
            else "--"
        )

        self._draw_text(
            painter,
            QRectF(5, 29, w - 10, 22),
            display,
            "#00D5FF",
            13,
            True,
        )

        bar_rect = QRectF(
            12,
            h * 0.59,
            w - 24,
            13,
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#294B64"))
        painter.drawRoundedRect(bar_rect, 5, 5)

        if value is not None:
            painter.setBrush(
                QColor(
                    self.properties.get(
                        "color",
                        "#00BCEB",
                    )
                )
            )

            painter.drawRoundedRect(
                QRectF(
                    bar_rect.x(),
                    bar_rect.y(),
                    bar_rect.width() * ratio,
                    bar_rect.height(),
                ),
                5,
                5,
            )

    # ======================================================
    # INDICATOR WIDGET
    # ======================================================

    def _draw_indicator(self, painter):
        value = self.properties.get("live_value")

        active = self._is_active(value)

        if value is None:
            color = QColor("#7898B7")
            label = "NO DATA"
        elif active:
            color = QColor("#20D68A")
            label = "ON"
        else:
            color = QColor("#647789")
            label = "OFF"

        diameter = min(
            30,
            self.widget_height * 0.33,
        )

        cx = self.widget_width / 2
        cy = self.widget_height * 0.56

        painter.setPen(
            QPen(color.lighter(130), 1)
        )

        painter.setBrush(color)

        painter.drawEllipse(
            QRectF(
                cx - diameter / 2,
                cy - diameter / 2,
                diameter,
                diameter,
            )
        )

        self._draw_text(
            painter,
            QRectF(
                5,
                cy + diameter / 2 + 2,
                self.widget_width - 10,
                16,
            ),
            label,
            color.name(),
            9,
            True,
        )

    # ======================================================
    # PILOT LAMP WIDGET
    # ======================================================

    def _draw_pilot_lamp(self, painter):
        value = self.properties.get("live_value")
        active = self._is_active(value)

        if value is None:
            color = QColor(self.properties.get("unknown_color", "#7898B7"))
            label = "NO DATA"
        elif active:
            color = QColor(self.properties.get("on_color", "#20D68A"))
            label = str(self.properties.get("on_text", "ON"))
        else:
            color = QColor(self.properties.get("off_color", "#647789"))
            label = str(self.properties.get("off_text", "OFF"))

        diameter = min(34.0, self.widget_height * 0.38, self.widget_width * 0.38)
        cx = self.widget_width / 2
        cy = self.widget_height * 0.53
        lamp = QRectF(cx - diameter / 2, cy - diameter / 2, diameter, diameter)

        # Outer bezel and subtle glow for the energized state.
        painter.setPen(QPen(QColor("#AFC5D6"), 1.5))
        painter.setBrush(QColor("#263F52"))
        painter.drawEllipse(lamp.adjusted(-4, -4, 4, 4))

        if active and value is not None:
            glow = QColor(color)
            glow.setAlpha(55)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(lamp.adjusted(-8, -8, 8, 8))

        painter.setPen(QPen(color.lighter(145), 1.2))
        painter.setBrush(color)
        painter.drawEllipse(lamp)

        self._draw_text(
            painter,
            QRectF(5, cy + diameter / 2 + 5, self.widget_width - 10, 17),
            label,
            color.name(),
            9,
            True,
        )

    # ======================================================
    # SWITCH WIDGET
    # ======================================================

    def _draw_switch(self, painter):
        active = self._is_active(
            self.properties.get("live_value")
        )

        w = self.widget_width
        h = self.widget_height

        track = QRectF(
            w * 0.25,
            h * 0.47,
            w * 0.50,
            22,
        )

        track_color = (
            QColor("#087D66")
            if active
            else QColor("#40566A")
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)

        painter.drawRoundedRect(
            track,
            11,
            11,
        )

        knob_x = (
            track.right() - 18
            if active
            else track.left() + 2
        )

        painter.setBrush(QColor("#EAF7FF"))

        painter.drawEllipse(
            QRectF(
                knob_x,
                track.top() + 2,
                18,
                18,
            )
        )

        self._draw_text(
            painter,
            QRectF(5, h - 22, w - 10, 15),
            "ON" if active else "OFF",
            track_color.name(),
            9,
            True,
        )

    # ======================================================
    # BUTTON WIDGET
    # ======================================================

    def _draw_button(self, painter):
        w = self.widget_width
        h = self.widget_height

        rect = QRectF(
            w * 0.15,
            h * 0.38,
            w * 0.70,
            h * 0.35,
        )

        painter.setPen(
            QPen(QColor("#48BDE5"), 1.5)
        )

        painter.setBrush(
            QColor("#087D66" if self.properties.get("pressed", False) else "#075A8B")
        )

        painter.drawRoundedRect(
            rect,
            7,
            7,
        )

        self._draw_text(
            painter,
            rect,
            self.properties.get("label", "BUTTON"),
            "#FFFFFF",
            10,
            True,
        )

    # ======================================================
    # INPUT WIDGET
    # ======================================================

    def _draw_input(self, painter):
        w = self.widget_width
        h = self.widget_height

        rect = QRectF(
            10,
            h * 0.42,
            w - 20,
            27,
        )

        painter.setPen(
            QPen(QColor("#37617D"), 1)
        )

        painter.setBrush(
            QColor("#061728")
        )

        painter.drawRoundedRect(
            rect,
            4,
            4,
        )

        value = self.properties.get(
            "live_value",
            "--",
        )

        self._draw_text(
            painter,
            rect.adjusted(7, 0, -7, 0),
            value,
            "#D9EEFA",
            10,
            False,
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
        )

    # ======================================================
    # LABEL WIDGET
    # ======================================================

    def _draw_label(self, painter):
        self._draw_text(
            painter,
            QRectF(
                5,
                25,
                self.widget_width - 10,
                self.widget_height - 30,
            ),
            self.properties.get(
                "text",
                self.widget_name,
            ),
            self.properties.get(
                "color",
                "#DCEBFA",
            ),
            int(self.properties.get("font_size", 12)),
            True,
        )

    # ======================================================
    # TREND WIDGET
    # ======================================================

    def _draw_trend(self, painter):
        w = self.widget_width
        h = self.widget_height

        chart = QRectF(
            12,
            32,
            w - 24,
            h - 48,
        )

        painter.setPen(
            QPen(QColor("#31536B"), 0.8)
        )

        for i in range(1, 4):
            y = chart.top() + chart.height() * i / 4

            painter.drawLine(
                QPointF(chart.left(), y),
                QPointF(chart.right(), y),
            )

        values = self.properties.get(
            "history",
            [],
        )

        if not isinstance(values, list) or len(values) < 2:
            values = [
                20, 28, 25, 35, 30, 42, 38, 48
            ]

        numeric_values = []

        for value in values[-30:]:
            number = self._numeric_value(value)

            if number is not None:
                numeric_values.append(number)

        if len(numeric_values) < 2:
            return

        minimum = min(numeric_values)
        maximum = max(numeric_values)

        if maximum <= minimum:
            maximum = minimum + 1

        path = QPainterPath()

        for index, value in enumerate(numeric_values):
            x = (
                chart.left()
                + index * chart.width()
                / (len(numeric_values) - 1)
            )

            y = (
                chart.bottom()
                - ((value - minimum) / (maximum - minimum))
                * chart.height()
            )

            if index == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)

        painter.setPen(
            QPen(
                QColor("#00D5FF"),
                2,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )

        painter.drawPath(path)

    # ======================================================
    # CHART WIDGET
    # ======================================================

    def _draw_chart(self, painter):
        w = self.widget_width
        h = self.widget_height

        chart = QRectF(
            12,
            34,
            w - 24,
            h - 48,
        )

        painter.setPen(
            QPen(QColor("#31536B"), 0.8)
        )

        painter.drawLine(
            QPointF(chart.left(), chart.bottom()),
            QPointF(chart.right(), chart.bottom()),
        )

        painter.drawLine(
            QPointF(chart.left(), chart.top()),
            QPointF(chart.left(), chart.bottom()),
        )

        values = self.properties.get(
            "history",
            [25, 42, 35, 60, 48],
        )

        if not isinstance(values, list) or not values:
            return

        numbers = []

        for value in values[-8:]:
            number = self._numeric_value(value)

            if number is not None:
                numbers.append(number)

        if not numbers:
            return

        minimum = min(0, min(numbers))
        maximum = max(numbers)

        if maximum <= minimum:
            maximum = minimum + 1

        count = len(numbers)
        gap = chart.width() / count

        painter.setPen(Qt.PenStyle.NoPen)

        painter.setBrush(
            QColor("#00AEEF")
        )

        for index, value in enumerate(numbers):
            ratio = (value - minimum) / (maximum - minimum)

            bar_height = chart.height() * ratio

            bar = QRectF(
                chart.left() + index * gap + gap * 0.18,
                chart.bottom() - bar_height,
                gap * 0.64,
                bar_height,
            )

            painter.drawRoundedRect(
                bar,
                2,
                2,
            )

    # ======================================================
    # IMAGE WIDGET
    # ======================================================

    def _draw_image(self, painter):
        self._draw_text(
            painter,
            QRectF(
                5,
                28,
                self.widget_width - 10,
                self.widget_height - 35,
            ),
            "IMAGE",
            "#8CAFC8",
            12,
            True,
        )

    # ======================================================
    # GENERIC WIDGET
    # ======================================================

    def _draw_generic(self, painter):
        self._draw_text(
            painter,
            QRectF(
                5,
                28,
                self.widget_width - 10,
                self.widget_height - 35,
            ),
            self.widget_type.upper(),
            "#00D5FF",
            12,
            True,
        )

    # ======================================================
    # PROPERTY METHODS
    # ======================================================

    def set_widget_name(self, name):
        self.widget_name = str(name)
        self.update()

    def set_widget_property(self, key, value):
        self.properties[key] = value
        self.update()

    def itemChange(self, change, value):
        if (
            change
            == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged
        ):
            self.update()

        return super().itemChange(change, value)

    # ======================================================
    # SERIALIZATION
    # ======================================================

    def to_dict(self):
        position = self.pos()

        properties = self.properties.copy()

        # Nilai runtime tidak disimpan sebagai konfigurasi project.
        properties.pop("live_value", None)
        properties.pop("quality", None)

        return {
            "id": self.widget_id,
            "type": self.widget_type,
            "name": self.widget_name,
            "position": {
                "x": position.x(),
                "y": position.y(),
            },
            "size": {
                "width": self.widget_width,
                "height": self.widget_height,
            },
            "properties": properties,
        }


# ==========================================================
# HMI VIEW
# ==========================================================

class HMIView(QGraphicsView):
    """
    Graphics View untuk HMI Editor.

    Fitur:
    - Zoom mouse wheel.
    - Grid.
    - Snap to grid.
    - Widget selection.
    - Widget movement.
    """

    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)

        self.grid_size = 20
        self.snap_enabled = True

        self.zoom_factor = 1.0
        self.min_zoom = 0.25
        self.max_zoom = 2.5

        self.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        self.setRenderHint(
            QPainter.RenderHint.TextAntialiasing
        )

        self.setViewportUpdateMode(
            QGraphicsView.ViewportUpdateMode.FullViewportUpdate
        )

        self.setTransformationAnchor(
            QGraphicsView.ViewportAnchor.AnchorUnderMouse
        )

        self.setResizeAnchor(
            QGraphicsView.ViewportAnchor.AnchorViewCenter
        )

        self.setAlignment(
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignTop
        )

        self.setDragMode(
            QGraphicsView.DragMode.RubberBandDrag
        )

        self.setBackgroundBrush(
            QColor("#071729")
        )

        self.setFrameShape(
            QGraphicsView.Shape.NoFrame
        )

        self.setStyleSheet("""
            QGraphicsView {
                background-color: #071729;
                border: none;
            }

            QScrollBar:vertical {
                background: #081C30;
                width: 10px;
                margin: 0px;
            }

            QScrollBar:horizontal {
                background: #081C30;
                height: 10px;
                margin: 0px;
            }

            QScrollBar::handle {
                background: #28506D;
                border-radius: 4px;
                min-height: 25px;
                min-width: 25px;
            }

            QScrollBar::add-line,
            QScrollBar::sub-line {
                height: 0px;
                width: 0px;
            }
        """)

    def drawBackground(self, painter, rect):
        painter.fillRect(
            rect,
            QColor("#071729"),
        )

        if not self.grid_size:
            return

        left = (
            int(rect.left() // self.grid_size)
            * self.grid_size
        )

        top = (
            int(rect.top() // self.grid_size)
            * self.grid_size
        )

        painter.setPen(
            QPen(QColor("#102A40"), 0.7)
        )

        x = left

        while x <= rect.right():
            painter.drawLine(
                QPointF(x, rect.top()),
                QPointF(x, rect.bottom()),
            )
            x += self.grid_size

        y = top

        while y <= rect.bottom():
            painter.drawLine(
                QPointF(rect.left(), y),
                QPointF(rect.right(), y),
            )
            y += self.grid_size

        # Major grid
        major_grid = self.grid_size * 5

        painter.setPen(
            QPen(QColor("#183B56"), 1)
        )

        x = (
            int(rect.left() // major_grid)
            * major_grid
        )

        while x <= rect.right():
            painter.drawLine(
                QPointF(x, rect.top()),
                QPointF(x, rect.bottom()),
            )
            x += major_grid

        y = (
            int(rect.top() // major_grid)
            * major_grid
        )

        while y <= rect.bottom():
            painter.drawLine(
                QPointF(rect.left(), y),
                QPointF(rect.right(), y),
            )
            y += major_grid

    def wheelEvent(self, event):
        factor = (
            1.15
            if event.angleDelta().y() > 0
            else 1 / 1.15
        )

        new_zoom = self.zoom_factor * factor

        if self.min_zoom <= new_zoom <= self.max_zoom:
            self.scale(factor, factor)
            self.zoom_factor = new_zoom

        event.accept()

    def snap_position(self, position):
        if not self.snap_enabled:
            return position

        grid = self.grid_size

        if grid <= 0:
            return position

        x = round(position.x() / grid) * grid
        y = round(position.y() / grid) * grid

        return QPointF(x, y)


# ==========================================================
# HMI WORKSPACE
# ==========================================================

class HMIWorkspace(QWidget):
    """
    Canvas workspace untuk FieldFlow HMI Builder.

    Public API:
        add_widget()
        remove_selected()
        get_selected_widget()
        get_all_widgets()
        clear_canvas()
        get_widget_data()
        set_snap_enabled()
        set_grid_size()
        set_zoom()

    Signals:
        selection_changed(object)
        widget_added(object)
        widget_removed(str)
    """

    selection_changed = Signal(object)
    widget_added = Signal(object)
    widget_removed = Signal(str)

    def __init__(
        self,
        parent=None,
        canvas_width=1920,
        canvas_height=1080,
    ):
        super().__init__(parent)

        self.canvas_width = canvas_width
        self.canvas_height = canvas_height

        self.scene = QGraphicsScene(self)

        self.scene.setSceneRect(
            0,
            0,
            canvas_width,
            canvas_height,
        )

        self.view = HMIView(
            self.scene,
            self,
        )

        self.view.setMinimumSize(400, 300)

        self._build_ui()

        self.scene.selectionChanged.connect(
            self._on_selection_changed
        )

    def _build_ui(self):
        layout = QVBoxLayout(self)

        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self.view)

        self.setStyleSheet("""
            QWidget {
                background-color: #071729;
            }
        """)

    # ======================================================
    # WIDGET MANAGEMENT
    # ======================================================

    def add_widget(
        self,
        widget_type="numeric",
        name=None,
        x=None,
        y=None,
        properties=None,
        width=150,
        height=90,
    ):
        item = HMIWidgetItem(
            widget_type=widget_type,
            name=name,
            width=width,
            height=height,
            properties=properties,
        )

        if x is None or y is None:
            center = self.view.mapToScene(
                self.view.viewport().rect().center()
            )

            position = QPointF(
                center.x() - width / 2,
                center.y() - height / 2,
            )

        else:
            position = QPointF(x, y)

        position = self.view.snap_position(position)

        item.setPos(position)

        self.scene.addItem(item)

        self.scene.clearSelection()
        item.setSelected(True)

        self.widget_added.emit(item)

        return item

    def remove_selected(self):
        selected = self.scene.selectedItems()

        for item in selected:
            if isinstance(item, HMIWidgetItem):
                widget_id = item.widget_id

                self.scene.removeItem(item)

                self.widget_removed.emit(widget_id)

    def clear_canvas(self):
        for item in self.get_all_widgets():
            self.scene.removeItem(item)

            self.widget_removed.emit(
                item.widget_id
            )

        self.selection_changed.emit(None)

    # ======================================================
    # SELECTION
    # ======================================================

    def _on_selection_changed(self):
        selected = self.get_selected_widget()

        self.selection_changed.emit(selected)

    def get_selected_widget(self):
        selected = self.scene.selectedItems()

        for item in selected:
            if isinstance(item, HMIWidgetItem):
                return item

        return None

    # ======================================================
    # DATA
    # ======================================================

    def get_all_widgets(self):
        return [
            item
            for item in self.scene.items()
            if isinstance(item, HMIWidgetItem)
        ]

    def get_widget_data(self):
        return [
            item.to_dict()
            for item in self.get_all_widgets()
        ]

    # ======================================================
    # EDITOR CONTROLS
    # ======================================================

    def set_snap_enabled(self, enabled):
        self.view.snap_enabled = bool(enabled)

    def set_grid_size(self, size):
        size = int(size)

        if size < 5:
            return

        self.view.grid_size = size
        self.scene.update()

    def set_zoom(self, zoom):
        zoom = float(zoom)

        if not (
            self.view.min_zoom
            <= zoom
            <= self.view.max_zoom
        ):
            return

        self.view.resetTransform()
        self.view.scale(zoom, zoom)

        self.view.zoom_factor = zoom

    def zoom_in(self):
        self.set_zoom(
            min(
                self.view.zoom_factor * 1.15,
                self.view.max_zoom,
            )
        )

    def zoom_out(self):
        self.set_zoom(
            max(
                self.view.zoom_factor / 1.15,
                self.view.min_zoom,
            )
        )

    # ======================================================
    # KEYBOARD
    # ======================================================

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Delete:
            self.remove_selected()
            event.accept()
            return

        super().keyPressEvent(event)

    def focusInEvent(self, event):
        self.view.setFocus()
        super().focusInEvent(event)
