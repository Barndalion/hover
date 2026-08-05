import os
import sys
from pathlib import Path
from core.file_record_factory import FileRecordFactory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.file_record import FileRecord
from core.errors import *

class Scanner:
    def __init__(self, Engine):
        self.engine = Engine
        self.SUPPORTED = {
                        ".pdf",
                        ".docx",
                        ".jpg",
                        ".jpeg",
                        ".png"
                    }
        self._total_files_scanned = 0
        self._total_supported_files = 0
        self._total_errors_encountered = 0


    def fast_scan(self):
        start_path = os.path.expanduser('~')  
        max_depth = 3
        print(f"Scanning files from {start_path}...")
        # os.walk will automatically go into Downloads, Desktop, etc.
        for root, dirs, files in os.walk(start_path):
            # --- Depth Control Logic ---
            # Calculate how deep we currently are relative to the start_path
            rel_path = os.path.relpath(root, start_path)
            if rel_path == '.':
                current_depth = 0
            else:
                # Count the folder separators to determine depth
                current_depth = rel_path.count(os.sep) + 1

            # If we hit max depth, clear the dirs list so os.walk stops digging
            if current_depth >= max_depth:
                dirs.clear() 
            # ---------------------------
            for file in files:
                # Combine the current folder path (root) with the file name
                self._total_files_scanned += 1
                if file.startswith("~$"):
                    continue
                if Path(file).suffix.lower() not in self.SUPPORTED:
                    continue
                absolute_path = os.path.join(root, file)
                self._total_supported_files += 1
                try:
                    record = FileRecordFactory.create_record(absolute_path)
                    print(f"Queued: {absolute_path}")
                    self.engine.add_job(record)   
                except OSError as e:
                    self._total_errors_encountered += 1
                    print(f"Could not access {absolute_path}: {e}")
                    continue

    def print_stats(self):
        print(f"[====Stats Review====] \n Total files scanned = {self._total_files_scanned} \n Total supported files = {self._total_supported_files}/{self._total_files_scanned} \n Total errors encountered = {self._total_errors_encountered}")

    def scan_folder(self, folder_path):
        """
        Non-recursive quick scan of a single folder - immediate files
        only, no subfolders. Used by FilesystemWatcher whenever it
        switches to a new folder the user is actively browsing.
        """
        print(f"Quick scan: {folder_path}")
        try:
            entries = os.scandir(folder_path)
        except OSError as e:
            print(f"Could not scan {folder_path}: {e}")
            return

        with entries:
            for entry in entries:
                if not entry.is_file(follow_symlinks=False):
                    continue
                if entry.name.startswith("~$"):
                    continue
                if Path(entry.name).suffix.lower() not in self.SUPPORTED:
                    continue
                self.engine.request_preview(entry.path)