
import logging
from time import monotonic, perf_counter

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCursor
from PySide6.QtGui import QGuiApplication

from GUI.hover_popup import HoverPopup
from GUI.explorer_context import ExplorerContext

log = logging.getLogger(__name__)


class HoverController:
    """
    Owns all hover-detection logic. Polls the cursor using Qt's event loop,
    figures out which Explorer folder/file the user is interacting with,
    and drives the watcher + popup accordingly.

    Everything about "does a preview exist" or "make one" goes through
    engine.get_status()/request_preview() - this class never touches
    the database or PreviewGenerator directly.

    Polling is deliberate: it keeps GUI operations on the main thread
    while checking the engine for preview status changes.

    Two small debounces sit on top of the raw poll:
      - HOVER_INTENT_MS: a file has to stay under the cursor for this
        long before we actually treat it as hovered.
      - HIDE_GRACE_MS: when the cursor leaves a file, we wait this long
        before hiding, in case it's just a gap between icons/rows.
    """

    POLL_INTERVAL_MS = 150
    PREVIEW_POLL_INTERVAL_MS = 250
    PREVIEW_TIMEOUT_MS = 30_000
    HOVER_INTENT_MS = 80
    HIDE_GRACE_MS = 150
    DEBUG = False

    def __init__(self, engine, watcher, explorer_context: ExplorerContext = None):
        self.engine = engine
        self.watcher = watcher
        self.explorer = explorer_context or ExplorerContext()

        self.popup = HoverPopup()

        self._hovered_path = None
        self._hover_candidate = None
        self._last_hover_pos = (0, 0)

        # Qt timers
        self._poll_timer = QTimer()
        self._poll_timer.timeout.connect(self._poll)

        self._intent_timer = QTimer()
        self._intent_timer.setSingleShot(True)
        self._intent_timer.timeout.connect(self._commit_hover)

        self._hide_timer = QTimer()
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._commit_hide)

        self._preview_timer = QTimer()
        self._preview_timer.setSingleShot(True)
        self._preview_timer.timeout.connect(self._check_pending_preview)

        # Path associated with the pending intent timer
        self._pending_intent_path = None

        # Position associated with the pending preview
        self._pending_preview_path = None
        self._pending_preview_pos = (0, 0)
        self._pending_preview_started_at = None

    def start(self):
        """Start periodic cursor polling."""
        self._poll_timer.start(self.POLL_INTERVAL_MS)

    def stop(self):
        """Stop all scheduled operations and hide the popup."""
        self._poll_timer.stop()
        self._intent_timer.stop()
        self._hide_timer.stop()
        self._clear_pending_preview()
        self.popup.hide()

    # -----------------------------
    # Polling loop
    # -----------------------------

    def _poll(self):
        pos = QCursor.pos()

        screen = QGuiApplication.screenAt(pos)
        dpr = screen.devicePixelRatio() if screen else 1.0

        physical_x = int(round(pos.x() * dpr))
        physical_y = int(round(pos.y() * dpr))
        qt_x, qt_y = pos.x(), pos.y()

        hwnd = self.explorer.get_window_under_cursor(physical_x, physical_y)

        folder = self.explorer.get_active_folder(hwnd)

        if self.DEBUG:
            log.debug(
                "Poll: physical=(%s, %s) hwnd=%s folder=%s",
                physical_x,
                physical_y,
                hwnd,
                folder,
            )

        if folder:
            self.watcher.change_folder(folder)

        hit_test_started = perf_counter()
        hovered = (
            self.explorer.get_file_under_cursor(
                physical_x,
                physical_y,
                folder_path=folder,
            )
            if folder
            else None
        )
        hit_test_ms = (perf_counter() - hit_test_started) * 1000
        if hit_test_ms >= self.POLL_INTERVAL_MS:
            log.warning(
                "Explorer file hit-test took %.1f ms in %s",
                hit_test_ms,
                folder,
            )

        if self.DEBUG:
            log.debug("Poll: hovered=%s", hovered)

        if hovered == self._hovered_path:
            if hovered:
                self.popup.move(qt_x, qt_y)
        else:
            self._on_hover_target_changed(hovered, qt_x, qt_y)

    # -----------------------------
    # Debounced hover state transitions
    # -----------------------------

    def _on_hover_target_changed(self, path, x, y):
        """The raw cursor target differs from what's currently committed/shown."""

        if path == self._hover_candidate:
            return

        log.debug("Hover target changed: %s", path)
        self._hover_candidate = path

        # Cancel pending hover intent
        self._intent_timer.stop()
        self._pending_intent_path = None

        if path is None:
            # Cursor left the file. Delay hiding to smooth over gaps.
            if not self._hide_timer.isActive():
                self._hide_timer.start(self.HIDE_GRACE_MS)
            return

        # A new file appeared under the cursor.
        # A pending hide no longer applies.
        self._hide_timer.stop()

        if path != self._hovered_path:
            self._hovered_path = None
            self._clear_pending_preview()
            self.popup.hide_immediately()

        self._last_hover_pos = (x, y)
        self._pending_intent_path = path

        self._intent_timer.start(self.HOVER_INTENT_MS)

    def _commit_hover(self):
        path = self._pending_intent_path
        self._pending_intent_path = None

        if path is None:
            return

        if path != self._hover_candidate:
            return

        x, y = self._last_hover_pos

        self._hovered_path = path
        self._show_for(path, x, y)

    def _commit_hide(self):
        if self._hover_candidate is not None:
            return

        self._hovered_path = None

        self._clear_pending_preview()

        self.popup.hide()

    # -----------------------------
    # Showing content for a committed hover
    # -----------------------------

    def _show_for(self, path, x, y):
        self._clear_pending_preview()

        status = self.engine.get_status(path)

        if status and status.status == "ready" and status.preview_path:
            self.popup.show_preview(status.preview_path, x, y)
            return

        if status and status.status == "failed":
            self.popup.show_unavailable(x, y)
            return

        self.popup.show_loading(x, y)

        self._pending_preview_started_at = monotonic()
        if self.engine.request_preview(path) is False:
            self._clear_pending_preview()
            self.popup.show_unavailable(x, y)
            return

        self._await_preview(path, x, y)

    def _clear_pending_preview(self):
        self._preview_timer.stop()
        self._pending_preview_path = None
        self._pending_preview_started_at = None

    def _await_preview(self, path, x, y):
        if path != self._hovered_path:
            return

        status = self.engine.get_status(path)

        if status and status.status == "ready":
            self._clear_pending_preview()
            if status.preview_path:
                self.popup.show_preview(status.preview_path, x, y)
            else:
                self.popup.show_unavailable(x, y)
            return

        if status and status.status == "failed":
            self._clear_pending_preview()
            self.popup.show_unavailable(x, y)
            return

        if self._pending_preview_started_at is None:
            self._pending_preview_started_at = monotonic()

        elapsed_ms = (monotonic() - self._pending_preview_started_at) * 1000
        remaining_ms = self.PREVIEW_TIMEOUT_MS - elapsed_ms
        if remaining_ms <= 0:
            self._clear_pending_preview()
            self.popup.show_unavailable(x, y)
            return

        self._pending_preview_path = path
        self._pending_preview_pos = (x, y)

        self._preview_timer.start(
            min(self.PREVIEW_POLL_INTERVAL_MS, max(1, int(remaining_ms)))
        )

    def _check_pending_preview(self):
        path = self._pending_preview_path
        x, y = self._pending_preview_pos

        self._await_preview(path, x, y)
