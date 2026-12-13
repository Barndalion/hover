
from PySide6.QtCore import Qt, QTimer, QRectF, QPoint, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget, QApplication


class HoverPopup(QWidget):
    """
    A small borderless, always-on-top window that appears beside the
    cursor and displays a preview image.

    Purely presentational. It receives an image path, a loading
    instruction, or a hide instruction.

    Rendering is handled by QPainter. Animation and spinner updates
    are handled by Qt's event loop.
    """

    OFFSET_X = 20
    OFFSET_Y = 20

    CARD_RADIUS = 10
    CARD_PAD = 14

    BG_COLOR = "#ffffff"
    BORDER_COLOR = "#d9d9d9"
    TEXT_COLOR = "#595959"
    SPINNER_COLOR = "#8a8a8a"

    FONT = QFont("Segoe UI", 9)

    FADE_STEPS = 8
    FADE_STEP_MS = 15

    SPINNER_INTERVAL_MS = 60
    SPINNER_STEP_DEG = 30

    def __init__(self, max_size: int = 320):
        super().__init__()

        self.max_size = max_size

        # Window configuration
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool |
            Qt.WindowType.WindowTransparentForInput
        )

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        self.setWindowOpacity(0.0)
        self.resize(1, 1)

        # Content state
        self._current_image = None
        self._visible = False
        self._content_mode = None

        # Fade animation
        self._fade_animation = None
        self._fade_target = 0.0

        # Spinner state
        self._spinner_timer = QTimer(self)
        self._spinner_timer.timeout.connect(self._tick_spinner)

        self._spinner_angle = 0
        self._spinner_radius = 12

    # -----------------------------
    # Public API
    # -----------------------------

    def show_loading(self, x: int, y: int):
        if self._content_mode != "loading":
            self._current_image = None
            self.resize(140, 90)
            self._content_mode = "loading"
            self._start_spinner()
            self.update()

        self._move_to(x, y)
        self._fade_in()

    def show_preview(self, image_path: str, x: int, y: int):
        pixmap = QPixmap(image_path)

        if pixmap.isNull():
            self.show_unavailable(x, y)
            return

        self._spinner_timer.stop()

        self._current_image = pixmap.scaled(
            self.max_size,
            self.max_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

        w = self._current_image.width() + self.CARD_PAD * 2
        h = self._current_image.height() + self.CARD_PAD * 2

        self.resize(w, h)
        self._content_mode = "image"

        self.update()
        self._move_to(x, y)
        self._fade_in()

    def show_unavailable(self, x: int, y: int):
        self._spinner_timer.stop()
        self._current_image = None

        self.resize(220, 90)
        self._content_mode = "unavailable"

        self.update()
        self._move_to(x, y)
        self._fade_in()

    def move(self, x: int, y: int):
        """Reposition without changing content."""
        if self._visible:
            self._move_to(x, y)

    def hide(self):
        self._spinner_timer.stop()
        self._fade_out()

    def hide_immediately(self):
        self._spinner_timer.stop()
        if self._fade_animation is not None:
            self._fade_animation.stop()
            self._fade_animation.deleteLater()
            self._fade_animation = None

        self._fade_target = 0.0
        super().hide()
        self._visible = False
        self._content_mode = None
        self._current_image = None

    # -----------------------------
    # Rendering
    # -----------------------------

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(
            1,
            1,
            self.width() - 2,
            self.height() - 2,
        )

        # Card background and border
        painter.setBrush(QColor(self.BG_COLOR))
        painter.setPen(QPen(QColor(self.BORDER_COLOR), 1))

        painter.drawRoundedRect(
            rect,
            self.CARD_RADIUS,
            self.CARD_RADIUS,
        )

        if self._content_mode == "image":
            if self._current_image:
                painter.setPen(Qt.PenStyle.NoPen)

                painter.drawPixmap(
                    self.CARD_PAD,
                    self.CARD_PAD,
                    self._current_image,
                )

        elif self._content_mode == "loading":
            self._draw_spinner(painter)
            self._draw_text(
                painter,
                "Loading preview",
                QRectF(0, self.height() - 35, self.width(), 25),
            )

        elif self._content_mode == "unavailable":
            self._draw_text(
                painter,
                "Preview unavailable",
                QRectF(12, 0, self.width() - 24, self.height()),
            )

        painter.end()

    def _draw_text(self, painter, text, rect):
        painter.setFont(self.FONT)
        painter.setPen(QColor(self.TEXT_COLOR))

        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignCenter,
            text,
        )

    def _draw_spinner(self, painter):
        cx = self.width() // 2
        cy = self.height() // 2 - 10
        r = self._spinner_radius

        spinner_rect = QRectF(
            cx - r,
            cy - r,
            r * 2,
            r * 2,
        )

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                QColor(self.SPINNER_COLOR),
                3,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )

        painter.drawArc(
            spinner_rect,
            self._spinner_angle * 16,
            100 * 16,
        )

    # -----------------------------
    # Spinner animation
    # -----------------------------

    def _start_spinner(self):
        self._spinner_angle = 0
        self._spinner_timer.start(self.SPINNER_INTERVAL_MS)

    def _tick_spinner(self):
        self._spinner_angle = (
            self._spinner_angle + self.SPINNER_STEP_DEG
        ) % 360

        self.update()

    # -----------------------------
    # Positioning
    # -----------------------------

    def _move_to(self, x: int, y: int):
        cursor_pos = QPoint(x, y)

        screen = QApplication.screenAt(cursor_pos)

        if screen is None:
            screen = QApplication.primaryScreen()

        if screen is None:
            return

        available = screen.availableGeometry()

        w = self.width()
        h = self.height()

        pos_x = x + self.OFFSET_X
        pos_y = y + self.OFFSET_Y

        if pos_x + w > available.right() + 1:
            pos_x = x - self.OFFSET_X - w

        if pos_y + h > available.bottom() + 1:
            pos_y = y - self.OFFSET_Y - h

        pos_x = max(available.left(), pos_x)
        pos_y = max(available.top(), pos_y)

        super().move(pos_x, pos_y)

    # -----------------------------
    # Fade in / out
    # -----------------------------

    def _fade_in(self):
        if not self._visible:
            self.setWindowOpacity(0.0)
            self.show()
            self._visible = True

        self._fade_to(1.0)

    def _fade_out(self):
        if not self._visible:
            return

        self._fade_to(0.0, on_complete=self._finish_fade_out)

    def _finish_fade_out(self):
        if self._fade_target != 0.0:
            return

        self.hide()
        self._visible = False
        self._content_mode = None
        self._current_image = None

    def _fade_to(self, target: float, on_complete=None):
        # Stop an existing fade animation
        if self._fade_animation is not None:
            self._fade_animation.stop()
            self._fade_animation.deleteLater()
            self._fade_animation = None

        self._fade_target = target

        animation = QPropertyAnimation(
            self,
            b"windowOpacity",
            self,
        )

        animation.setDuration(
            self.FADE_STEPS * self.FADE_STEP_MS
        )

        animation.setStartValue(self.windowOpacity())
        animation.setEndValue(target)

        animation.setEasingCurve(
            QEasingCurve.Type.Linear
        )

        if on_complete:
            animation.finished.connect(on_complete)

        self._fade_animation = animation
        animation.start()
