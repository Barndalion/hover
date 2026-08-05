from core.file_record import FileRecord
import os

class FileRecordFactory:
     
    @staticmethod
    def create_record(path: str) -> FileRecord:

        record = FileRecord(
            path=path,
            size=0,
            extension="",
            modified_time=0.0,
            creation_time=0.0,
        )
        # Grab the metadata for the file
        file_stats = os.stat(path)
        
        # 1. Get file size in bytes
        record.size = file_stats.st_size
        
        # 2. Get last modified time (convert timestamp to readable date)
        record.modified_time = file_stats.st_mtime

        #3. get the suffix
        record.extension = os.path.splitext(path)[1].lower()
        
        # 4. Get creation time
        record.creation_time = file_stats.st_birthtime

        return record
