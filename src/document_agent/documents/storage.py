#This file handles hashing and copying documents
import hashlib
import shutil
from pathlib import Path


class DocumentStorage:

    def __init__(self, storage_dir: Path):
        self.storage_dir = storage_dir

    def calculate_hash(self, file_path: Path) -> str:
        """Calculate SHA-256 hash of a file."""

        sha256 = hashlib.sha256()

        with file_path.open("rb") as file:
            while True:
                chunk = file.read(4096)

                if chunk == b"":                             #b"" represents an empty byte sequence
                    break

                sha256.update(chunk)

        return sha256.hexdigest()

    def copy_to_storage(self,file_path: Path,file_hash: str, owner_id:str,) -> Path:
        """Copy a file into managed storage."""

        if not owner_id:
            raise ValueError("owner id is required for file storage")

        user_storage_dir = self.storage_dir/owner_id

        user_storage_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        destination = (
            user_storage_dir /
            f"{file_hash}_{file_path.name}"
        )

        shutil.copy2(file_path, destination)

        return destination
