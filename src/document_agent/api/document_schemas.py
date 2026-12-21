
# This file defines API request/response data structures.

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from typing import Any, Literal


DocumentType = Literal[
    "invoice",
    "resume",
    "bank_statement",
    "agreement",
    "textbook",
    "unknown",
]


class ExtractedField(BaseModel):
    """Represents dynamically extracted document field."""

    model_config = ConfigDict(extra="forbid")

    value: Any
    page: int | None = Field(default=None, ge=1, strict=True)
    evidence: str | None = None


class ExtractionResult(BaseModel):
    """Contains extracted fields and missing expected fields."""

    model_config = ConfigDict(extra="forbid")

    fields: dict[str, ExtractedField] = Field(default_factory=dict)
    missing_expected_fields: list[str] = Field(default_factory=list)


class DocumentResponse(BaseModel):
    """Defines the document information returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    original_name: str
    file_type: str
    size_bytes: int
    status: str
    imported_at: datetime
    page_count: int | None = None
    preview: str | None = None

    # Indicates whether OCR was used during PDF processing.
    has_ocr: bool = False

    document_type: DocumentType = "unknown"

    extraction_status: Literal[
        "pending",
        "processing",
        "completed",
        "partially_completed",
        "failed",
        "unsupported",
    ] = "pending"

    extracted_details: ExtractionResult | None = None
