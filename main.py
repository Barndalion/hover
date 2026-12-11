
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QCursor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from core.engine import PreviewEngine
from core.background.watcher import FilesystemWatcher
from GUI.hover_controller import HoverController


APP_NAME = "Hover"


def _make_tray_icon():
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(70, 130, 220))
    painter.drawRoundedRect(4, 4, 56, 56, 14, 14)
    painter.setBrush(QColor(255, 255, 255))
    painter.drawEllipse(20, 20, 24, 24)
    painter.end()

    return QIcon(pixmap)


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
    app = QApplication([])

    # The application has no conventional main window.
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(APP_NAME)

    tray_icon, tray_menu = _start_tray_icon(app)
    if tray_icon is None:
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


if __name__ == "__main__":
    main()
