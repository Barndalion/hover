import sqlite3
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.file_record import FileRecord


class Database:
    def __init__(self, db_folder: Optional[str] = None):
        base_folder = (
            Path(db_folder)
            if db_folder
            else Path(__file__).resolve().parent.parent / "database"
        )

        base_folder.mkdir(parents=True, exist_ok=True)

        self.db_path = base_folder / "files.db"

        self._initialize()

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize(self):
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS files(
                    uuid TEXT PRIMARY KEY,
                    path TEXT NOT NULL UNIQUE,
                    extension TEXT,
                    size INTEGER,
                    modified_time REAL,
                    creation_time REAL,
                    preview_path TEXT,
                    status TEXT,
                    last_indexed REAL
                )
                """
            )
            conn.commit()

    # -----------------------------
    # Conversion Helpers
    # -----------------------------

    def _record_to_row(self, record: FileRecord):
        return (
            record.uuid,
            record.path,
            record.extension,
            record.size,
            record.modified_time,
            record.creation_time,
            record.preview_path,
            record.status,
            record.last_indexed,
        )

    def _row_to_record(self, row):
        if row is None:
            return None

        return FileRecord(
            uuid=row["uuid"],
            path=row["path"],
            extension=row["extension"],
            size=row["size"],
            modified_time=row["modified_time"],
            creation_time=row["creation_time"],
            preview_path=row["preview_path"],
            status=row["status"],
            last_indexed=row["last_indexed"],
        )

    # -----------------------------
    # CRUD
    # -----------------------------

    def insert_file(self, record: FileRecord):
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO files(
                    uuid,
                    path,
                    extension,
                    size,
                    modified_time,
                    creation_time,
                    preview_path,
                    status,
                    last_indexed
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                self._record_to_row(record),
            )
            conn.commit()

    def update_file(self, record: FileRecord):
        row = self._record_to_row(record)

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE files
                SET
                    path = ?,
                    extension = ?,
                    size = ?,
                    modified_time = ?,
                    creation_time = ?,
                    preview_path = ?,
                    status = ?,
                    last_indexed = ?
                WHERE uuid = ?
                """,
                (
                    row[1],
                    row[2],
                    row[3],
                    row[4],
                    row[5],
                    row[6],
                    row[7],
                    row[8],
                    row[0],
                ),
            )
            conn.commit()

    def get_file(self, uuid: str):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM files WHERE uuid = ?",
                (uuid,),
            ).fetchone()

            return self._row_to_record(row)

    def get_file_by_path(self, path: str):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM files WHERE path = ?",
                (path,),
            ).fetchone()

            return self._row_to_record(row)

    def list_files(self, status: Optional[str] = None):
        with self._connect() as conn:

            if status is None:
                rows = conn.execute(
                    "SELECT * FROM files ORDER BY last_indexed DESC"
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT *
                    FROM files
                    WHERE status = ?
                    ORDER BY last_indexed DESC
                    """,
                    (status,),
                ).fetchall()

            return [self._row_to_record(row) for row in rows]

    # -----------------------------
    # Small Updates
    # -----------------------------

    def update_status(self, uuid: str, status: str):
        with self._connect() as conn:
            conn.execute(
                "UPDATE files SET status = ? WHERE uuid = ?",
                (status, uuid),
            )
            conn.commit()

    def update_preview_path(self, uuid: str, preview_path: str):
        with self._connect() as conn:
            conn.execute(
                "UPDATE files SET preview_path = ? WHERE uuid = ?",
                (preview_path, uuid),
            )
            conn.commit()

    def update_last_indexed(self, uuid: str, timestamp: float):
        with self._connect() as conn:
            conn.execute(
                "UPDATE files SET last_indexed = ? WHERE uuid = ?",
                (timestamp, uuid),
            )
            conn.commit()

    # -----------------------------
    # Deletes
    # -----------------------------

    def delete_file(self, uuid: str):
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM files WHERE uuid = ?",
                (uuid,),
            )
            conn.commit()

    def clear_all(self):
        with self._connect() as conn:
            conn.execute("DELETE FROM files")
            conn.commit()