
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


documentType = Literal[
    "invoice",
    "resume",
    "bank_statement",
    "agreement",
    "textbook",
    "unknown",
]


class ExtractedField(BaseModel):
    """Represents one dynamically extracted document field."""

    model_config = ConfigDict(extra="forbid")

    value: Any

    page: int | None = Field(
        default=None,
        ge=1,
        strict=True,
    )

    evidence: str | None = None


class ExtractionResult(BaseModel):
    """Represents the complete extraction result."""

    model_config = ConfigDict(extra="forbid")

    fields: dict[str, ExtractedField] = Field(
        default_factory=dict
    )

    missing_expected_fields: list[str] = Field(
        default_factory=list
    )


class DocumentIntelligenceResult(BaseModel):
    """Represents the document classification and extraction result."""

    model_config = ConfigDict(extra="forbid")

    document_type: documentType

    extraction_status: Literal[
        "completed",
        "partially_completed",
        "failed",
        "unsupported",
    ]

    extracted_details: ExtractionResult
