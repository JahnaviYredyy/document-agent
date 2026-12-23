"""Database operations for normalized extracted document fields."""

import json
from typing import Any
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from document_agent.database.document_field import DocumentField


def format_field_value_text(value: Any) -> str:
    """Convert any extracted JSON value into searchable plain text."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        parts = [format_field_value_text(item) for item in value]
        return ", ".join(part for part in parts if part)
    if isinstance(value, dict):
        parts = [
            f"{key.replace('_', ' ')}: {format_field_value_text(item)}"
            for key, item in value.items()
        ]
        return "; ".join(part for part in parts if part)
    return json.dumps(value, ensure_ascii=False, default=str)


def build_field_embedding_text(
    field_name: str,
    description: str,
    value_text: str,
    evidence: str | None,
) -> str:
    """Build the text representation embedded for semantic field search."""
    readable_name = field_name.replace("_", " ").strip()
    parts = [readable_name]
    if description and description.strip():
        parts.append(description.strip())
    if value_text and value_text.strip():
        parts.append(f"Value: {value_text.strip()}")
    if evidence and evidence.strip():
        parts.append(f"Evidence: {evidence.strip()}")
    return ". ".join(parts)


class DocumentFieldRepository:
    """Handles database operations for extracted document fields and embeddings."""

    def __init__(self, db: Session):
        self.db = db

    def replace_for_document(
        self,
        document_id: str,
        fields: list[dict[str, Any]],
    ) -> list[DocumentField]:
        """Replace all extracted field rows for a document atomically."""
        db_fields = [
            DocumentField(
                id=str(uuid4()),
                document_id=document_id,
                field_name=field["field_name"][:120],
                description=field.get("description") or "",
                data_type=(field.get("data_type") or "unknown")[:30],
                value_json=field["value_json"],
                value_text=field["value_text"],
                page=field.get("page"),
                evidence=field.get("evidence"),
                embedding=field["embedding"],
            )
            for field in fields
        ]

        try:
            self.db.execute(
                delete(DocumentField).where(
                    DocumentField.document_id == document_id
                )
            )
            if db_fields:
                self.db.add_all(db_fields)
            self.db.commit()
            return db_fields
        except Exception:
            self.db.rollback()
            raise

    def get_by_document_id(self, document_id: str) -> list[DocumentField]:
        """Retrieve all extracted field rows belonging to a document."""
        statement = (
            select(DocumentField)
            .where(DocumentField.document_id == document_id)
            .order_by(DocumentField.field_name)
        )
        return list(self.db.scalars(statement).all())

    def delete_by_document_id(self, document_id: str) -> int:
        """Delete all extracted field rows belonging to a document."""
        try:
            result = self.db.execute(
                delete(DocumentField).where(
                    DocumentField.document_id == document_id
                )
            )
            self.db.commit()
            return result.rowcount or 0
        except Exception:
            self.db.rollback()
            raise
