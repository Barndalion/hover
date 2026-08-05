import tkinter as tk

from GUI.hover_popup import HoverPopup
from GUI.explorer_context import ExplorerContext


class HoverController:
    """
    Owns all hover-detection logic. Polls the cursor on a Tk timer,
    figures out which Explorer folder/file the user is interacting
    with, and drives the watcher + popup accordingly.

    Everything about "does a preview exist" or "make one" goes through
    engine.get_status()/request_preview() - this class never touches
    the database or PreviewGenerator directly.

    Polling (rather than a callback from the engine's worker thread) is
    deliberate: Tk widgets can only be touched from the main thread, so
    a worker-thread callback would need its own thread-safe hand-off
    back to the GUI thread anyway - which is the same amount of
    machinery as just checking get_status() on a timer.
    """

    POLL_INTERVAL_MS = 150
    PREVIEW_POLL_INTERVAL_MS = 250
    DEBUG = False

    def __init__(self, root: tk.Tk, engine, watcher, explorer_context: ExplorerContext = None):
        self.root = root
        self.engine = engine
        self.watcher = watcher
        self.explorer = explorer_context or ExplorerContext()

        self.popup = HoverPopup(root)

        self._hovered_path = None
        self._pending_preview_check = None

    def start(self):
        self._poll()

    # -----------------------------
    # Polling loop
    # -----------------------------

    def _poll(self):
        x, y = self.root.winfo_pointerxy()
        hwnd = self.explorer.get_window_under_cursor(x, y)

        folder = self.explorer.get_active_folder(hwnd)
        if self.DEBUG:
            print(f"HoverController poll: x={x} y={y} hwnd={hwnd} folder={folder}")
        if folder:
            self.watcher.change_folder(folder)

        hovered = self.explorer.get_file_under_cursor(x, y)
        if self.DEBUG:
            print(f"HoverController poll: hovered={hovered}")

        if hovered != self._hovered_path:
            self._on_hover_change(hovered, x, y)
        elif hovered:
            self.popup.move(x, y)

        self.root.after(self.POLL_INTERVAL_MS, self._poll)

    # -----------------------------
    # Hover state transitions
    # -----------------------------

    def _on_hover_change(self, path, x, y):
        self._hovered_path = path

        if self._pending_preview_check is not None:
            self.root.after_cancel(self._pending_preview_check)
            self._pending_preview_check = None

        if path is None:
            self.popup.hide()
            return

        status = self.engine.get_status(path)

        if status and status.status == "ready" and status.preview_path:
            self.popup.show_preview(status.preview_path, x, y)
            return

        if status and status.status == "failed":
            self.popup.show_unavailable(x, y)
            return

        self.popup.show_loading(x, y)
        self.engine.request_preview(path)
        self._await_preview(path, x, y)

    def _await_preview(self, path, x, y):
        if path != self._hovered_path:
            return  # user moved on - stop chasing this preview

        status = self.engine.get_status(path)

        if status and status.status == "ready" and status.preview_path:
            self.popup.show_preview(status.preview_path, x, y)
            return

        if status and status.status == "failed":
            self.popup.show_unavailable(x, y)
            return

        self._pending_preview_check = self.root.after(
            self.PREVIEW_POLL_INTERVAL_MS,
            lambda: self._await_preview(path, x, y),
        )