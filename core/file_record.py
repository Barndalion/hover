from dataclasses import dataclass
from typing import Optional

SUPPORTED = {".pdf",".docx",".jpg",".jpeg",".png"}

@dataclass(slots=True)
class FileRecord:
    uuid: Optional[str] = None
    path: str = ""
    extension: str = ""
    size: int = 0
    modified_time: float = 0
    creation_time: float = 0
    preview_path: Optional[str] = None
    status: str = "new"
    last_indexed: float = 0

@dataclass
class DeleteJob:
    """
    A lightweight job type for files that no longer exist on disk.
    Kept separate from FileRecord since we can't os.stat() a file
    that's already been deleted - all we have is its path.
    """
    path: str