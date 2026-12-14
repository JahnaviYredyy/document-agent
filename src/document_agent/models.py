#This file defines the document structure

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4


@dataclass
class Document:
    id: str
    original_name: str
    file_type: str
    sha256: str
    size_bytes: int
    stored_path: str
    status: str
    imported_at: str
    page_count: int | None = None
    owner_id: str | None = None

    def __post_init__(self) ->None:
        """Validate document information after object creation."""
        if not self.original_name.strip():
            raise ValueError("Document name cannot be empty.")
        if not self.file_type.startswith("."):
            raise ValueError("File type must start with a dot")
        if len(self.sha256)!=64:
            raise ValueError(
                "SHA-256 hash must contain 64 characters"
            )
        if not all(
            char in "0123456789abcdef"
            for char in self.sha256.lower()
        ):
            raise ValueError("Invalid SHA-256 hash")

        if self.size_bytes<0:
            raise ValueError("File size cannot be negative")
        if not self.stored_path.strip():
            raise ValueError("Stored path cannot be empty")
        if not self.status.strip():
            raise ValueError("Document status cannot be empty")
        if self.page_count is not None and self.page_count<0:
            raise ValueError("Page count cannot be negative")

    @classmethod
    def create(
        cls,
        original_name: str,
        file_type: str,
        sha256: str,
        size_bytes: int,
        stored_path: str,
        status: str,
        page_count: int | None = None,
        owner_id: str | None = None,
    ) ->"Document":
        """Create a new Document object"""

        return cls(
            id=str(uuid4()),
            original_name=original_name,
            file_type=file_type,
            sha256=sha256,
            size_bytes=size_bytes,
            stored_path=stored_path,
            status=status,
            imported_at=datetime.now(timezone.utc).isoformat(),
            page_count=page_count,
            owner_id=owner_id,
        )
