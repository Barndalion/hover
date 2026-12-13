import logging
import sys
from pathlib import Path

from PySide6.QtGui import QCursor, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from core.logging_config import configure_logging

LOG_FILE = configure_logging()
log = logging.getLogger(__name__)
log.info("Logging to %s", LOG_FILE)

from core.engine import PreviewEngine
from core.background.watcher import FilesystemWatcher
from GUI.hover_controller import HoverController
from GUI.explorer_context import enable_dpi_awareness

APP_NAME = "Hover"
ICON_PATH = (
    Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    / "assets"
    / "Angular DB Monogram on Black.ico"
)


def _make_tray_icon():
    icon = QIcon(str(ICON_PATH))
    try:
        if icon.isNull():
            raise RuntimeError(f"Could not load tray icon: {ICON_PATH}")
    except:
        print("e")
    return icon


def _start_tray_icon(app):
    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(
            None,
            APP_NAME,
            "The Windows notification area is unavailable. Hover cannot start.",
        )
        return None, None

    tray_icon = QSystemTrayIcon(_make_tray_icon(), app)
    tray_icon.setToolTip(APP_NAME)

    menu = QMenu()
    menu.addAction("Quit Hover", app.quit)
    tray_icon.setContextMenu(menu)

    def show_menu_on_click(reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            menu.popup(QCursor.pos())

    tray_icon.activated.connect(show_menu_on_click)
    tray_icon.show()
    return tray_icon, menu


def main():
    # Initialize Qt
    enable_dpi_awareness()
    app = QApplication([])

    # The application has no conventional main window.
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(APP_NAME)
    log.info("Starting %s", APP_NAME)

    tray_icon, tray_menu = _start_tray_icon(app)
    if tray_icon is None:
        log.error("System tray is unavailable; shutting down")
        return

    # Initialize backend
    engine = PreviewEngine()
    engine.start()

    watcher = FilesystemWatcher(engine)

    # Initialize frontend controller
    controller = HoverController(engine, watcher)
    controller.start()

    try:
        app.exec()

    except KeyboardInterrupt:
        pass

    finally:
        # Stop frontend timers and hide popup
        controller.stop()

        # Stop background services
        tray_icon.hide()

        watcher.stop()
        engine.stop()
        log.info("Stopped %s", APP_NAME)


if __name__ == "__main__":
    main()
