import tkinter as tk
import threading

from core.engine import PreviewEngine
from core.background.watcher import FilesystemWatcher
from GUI.hover_controller import HoverController


def _run_startup_scan(engine: PreviewEngine):
    """
    Walk the user's home folder and queue every supported file for
    indexing. Runs on its own thread since os.walk over a few levels
    of a home directory can take real time, and we don't want to
    block Tk from ever reaching mainloop() while that happens.
    """
    engine.scanner.fast_scan()
    engine.scanner.print_stats()


def main():
    engine = PreviewEngine()
    engine.start()

    scan_thread = threading.Thread(
        target=_run_startup_scan,
        args=(engine,),
        daemon=True,
    )
    scan_thread.start()

    watcher = FilesystemWatcher(engine)

    root = tk.Tk()
    root.overrideredirect(True)
    root.geometry("1x1+0+0")
    root.attributes("-alpha", 0)
    root.lower()

    controller = HoverController(root, engine, watcher)
    controller.start()

    try:
        root.mainloop()
    finally:
        watcher.stop()
        engine.stop()


if __name__ == "__main__":
    main()