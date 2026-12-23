
# This file defines API request/response data structures.

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

DocumentType = str


class ExtractedField(BaseModel):
    """Represents dynamically extracted document field."""

    model_config = ConfigDict(extra="forbid")

    value: Any
    description: str = ""
    data_type: str = "unknown"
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
    has_ocr: bool = False
    ocr_engine: str | None = None
    ocr_confidence: float | None = None
    show_ocr_confidence: bool = True
    processing_stage: str | None = None
    processing_progress: int | None = None
    processing_message: str | None = None

    document_type: DocumentType = "unknown"

    # Contains extracted fields and missing expected fields.
    extracted_details: ExtractionResult | None = None
