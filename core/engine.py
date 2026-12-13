import logging
import sys
import itertools
from pathlib import Path
from queue import Empty, PriorityQueue
import threading

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.database import Database
from core.preview_generator import PreviewGenerator
from core.scanner import Scanner
from core.file_record import FileRecord, DeleteJob
from core.file_record_factory import FileRecordFactory

import uuid
import time

log = logging.getLogger(__name__)


class PreviewEngine:
    def __init__(self):
        self.database = Database()
        self.preview_generator = PreviewGenerator()
        self.scanner = Scanner(self)
        self.jobs = PriorityQueue()
        self._counter = itertools.count()
        self._stop_event = threading.Event()
        self._stop_sentinel = object()

        self.worker = threading.Thread(target=self._worker_loop, daemon=True)

    def _needs_reindex(self, existing, record):
        return (
            existing.size != record.size or
            existing.modified_time != record.modified_time or
            existing.extension != record.extension or
            existing.status == "failed"
        )
    
    def start(self):
        if not self.worker.is_alive():
            self._stop_event.clear()
            self.worker = threading.Thread(target=self._worker_loop, daemon=True)
            self.worker.start()

    def stop(self):
        self._stop_event.set()
        self.jobs.put(self._job_item(100, self._stop_sentinel))

        if self.worker.is_alive():
            self.worker.join(timeout=2)

    def _generate_UUID(self):
        return str(uuid.uuid4())

    def _job_item(self, priority: int, record):
        return (priority, next(self._counter), record)

    def add_job(self, record: FileRecord, priority: int = 10):
        self.jobs.put(self._job_item(priority, record))
  

    def add_delete_job(self, path: str, priority: int = 10):
        self.jobs.put(self._job_item(priority, DeleteJob(path)))
        

    # -----------------------------
    # GUI-facing API
    #
    # These two methods are the entire surface the GUI layer touches.
    # Everything else on this class is internal wiring.
    # -----------------------------

    def request_preview(self, path: str) -> bool:
        """
        Ensure a preview is queued for `path`. Safe to call for files
        that are already indexed and unchanged - process() will just
        no-op once it sees nothing needs reindexing. Scanner, the
        watcher, and HoverController all funnel through here instead
        of building FileRecords themselves.

        Returns False when the file cannot be accessed and no job is queued.
        """
        try:
            record = FileRecordFactory.create_record(path)
        except OSError as e:
            log.warning("Could not access %s: %s", path, e)
            return False
        self.add_job(record, priority=1)
        return True

    def get_status(self, path: str):
        """
        Read-only lookup for the GUI layer: returns the indexed
        FileRecord for `path` (status, preview_path, etc.), or None
        if it hasn't been indexed yet.
        """
        return self.database.get_file_by_path(path)

    def process(self, record):
        existing = self.database.get_file_by_path(record.path)

        if isinstance(record,DeleteJob):
            self._handle_delete(record.path)
        elif existing is None:
            self._handle_new_file(record)
        else:
            self._handle_existing_file(existing, record)

    def _handle_new_file(self, record: FileRecord):
        record.uuid = self._generate_UUID()
        record.status = "indexing"
        record.last_indexed = time.time()

        # Store initial file metadata
        self.database.insert_file(record)

        try:
            preview_path = self.preview_generator.generate(record)

            record.preview_path = str(preview_path)
            record.status = "ready"

            self.database.update_preview_path(
                record.uuid,
                record.preview_path
            )

            self.database.update_status(
                record.uuid,
                record.status
            )

        except Exception:
            log.exception("Preview generation failed for %s", record.path)
            self.database.update_status(
                record.uuid,
                "failed"
            )

    def _handle_existing_file(self, existing: FileRecord, record: FileRecord):

        # File has not changed
        if not self._needs_reindex(existing, record):
            return

        # Preserve existing identity
        record.uuid = existing.uuid
        record.preview_path = existing.preview_path
        record.status = "indexing"
        record.last_indexed = time.time()

        self.database.update_file(record)

        try:
            preview_path = self.preview_generator.generate(record)

            record.preview_path = str(preview_path)
            record.status = "ready"

            self.database.update_preview_path(
                record.uuid,
                record.preview_path
            )

            self.database.update_status(
                record.uuid,
                record.status
            )

        except Exception:
            log.exception("Preview regeneration failed for %s", record.path)
            self.database.update_status(
                record.uuid,
                "failed"
            )

    def _handle_delete(self, path: str):
        existing = self.database.get_file_by_path(path)
 
        if existing is None:
            return
 
        if existing.preview_path:
            preview_file = Path(existing.preview_path)
            try:
                if preview_file.exists():
                    preview_file.unlink()
            except OSError as e:
                log.warning("Could not remove preview file %s: %s", preview_file, e)
 
        self.database.delete_file(existing.uuid)

    def _worker_loop(self):
        while not self._stop_event.is_set():
            try:
                _, _, record = self.jobs.get(timeout=0.5)
            except Empty:
                continue

            if record is self._stop_sentinel:
                self.jobs.task_done()
                break

            try:
                self.process(record)

            except Exception:
                log.exception("Processing failed for %s", record.path)

            finally:
                self.jobs.task_done()