import logging
import sys
import threading
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from core.file_record import SUPPORTED

log = logging.getLogger(__name__)

TEMP_FILE_PATTERN = re.compile(
    r"^(?:~\$|\.~lock\.|\.tmp$|.*\.tmp$|.*\.temp$|.*\.bak$|.*\.swp$|.*\.swo$|.*\.crdownload$)",
    re.IGNORECASE
)

class _DebouncedHandler(FileSystemEventHandler):
    """
    Translates raw OS filesystem events into engine calls.

    Editors and browsers rarely write a file in one clean shot - a save
    can fire CREATE + several MODIFY events in quick succession while the
    file is still being written to disk. We debounce per-path so the
    engine only sees one request once the path has "settled".
    """

    DEBOUNCE_SECONDS = 1.5

    def __init__(self, engine):
        self.engine = engine
        self.supported = SUPPORTED

        self._timers = {}
        self._lock = threading.Lock()

    # -----------------------------
    # Filters
    # -----------------------------

    def _should_handle(self, path: str) -> bool:
        name = Path(path).name

        if TEMP_FILE_PATTERN.search(name):
            return False
        return Path(path).suffix.lower() in self.supported

    # -----------------------------
    # Debounce
    # -----------------------------

    def _debounce(self, path, callback):
        with self._lock:
            existing = self._timers.get(path)
            if existing:
                existing.cancel()

            timer = threading.Timer(self.DEBOUNCE_SECONDS, self._fire, args=(path, callback))
            timer.daemon = True
            self._timers[path] = timer
            timer.start()

    def _fire(self, path, callback):
        with self._lock:
            self._timers.pop(path, None)
        try:
            callback(path)
        except Exception:
            log.exception("Debounced file event failed for %s", path)

    def _cancel_pending(self, path):
        with self._lock:
            timer = self._timers.pop(path, None)
        if timer:
            timer.cancel()

    def cancel_all(self):
        with self._lock:
            for timer in self._timers.values():
                timer.cancel()
            self._timers.clear()

    # -----------------------------
    # Watchdog callbacks
    # -----------------------------

    def on_created(self, event):
        if event.is_directory or not self._should_handle(event.src_path):
            return
        self._debounce(event.src_path, self.engine.request_preview)

    def on_modified(self, event):
        if event.is_directory or not self._should_handle(event.src_path):
            return
        self._debounce(event.src_path, self.engine.request_preview)

    def on_deleted(self, event):
        if event.is_directory or not self._should_handle(event.src_path):
            return
        self._cancel_pending(event.src_path)
        self.engine.add_delete_job(event.src_path)

    def on_moved(self, event):
        # Renames come through as a single "moved" event with both paths
        if event.is_directory:
            return
        if self._should_handle(event.src_path):
            self._cancel_pending(event.src_path)
            self.engine.add_delete_job(event.src_path)
        if self._should_handle(event.dest_path):
            self._debounce(event.dest_path, self.engine.request_preview)


class FilesystemWatcher:
    """
    Watches exactly one folder at a time: whichever folder the user is
    currently browsing in Explorer. There is a single long-lived
    Observer thread for the app's whole lifetime; switching folders just
    unschedules the old watch and schedules the new one on it, rather
    than tearing down and recreating the Observer each time.

    Non-recursive by design - only the files visible in the current
    Explorer view are watched, not subfolders.
    """

    def __init__(self, engine):
        self.engine = engine
        self.observer = Observer()
        self.handler = _DebouncedHandler(engine)
        self._watch = None
        self._current_folder = None

    def start(self, folder_path: str):
        """Begin watching folder_path. Also handles switching folders."""
        if folder_path == self._current_folder:
            return

        if not Path(folder_path).is_dir():
            log.warning("Skipping non-filesystem folder %s", folder_path)
            return

        if not self.observer.is_alive():
            self.observer.start()

        if self._watch is not None:
            self.observer.unschedule(self._watch)
            self.handler.cancel_all()

        self.engine.scanner.scan_folder(folder_path)
        self._watch = self.observer.schedule(self.handler, folder_path, recursive=False)
        self._current_folder = folder_path
        log.info("Watching Explorer folder %s", folder_path)

    def change_folder(self, folder_path: str):
        """Explicit entry point for switching the single active watch."""
        self.start(folder_path)

    def stop(self):
        """Stop watching and shut the observer thread down entirely."""
        if self._watch is not None:
            self.observer.unschedule(self._watch)
            self._watch = None
        self.handler.cancel_all()
        self._current_folder = None

        if self.observer.is_alive():
            self.observer.stop()
            self.observer.join(timeout=2)

        log.info("Filesystem watcher stopped")