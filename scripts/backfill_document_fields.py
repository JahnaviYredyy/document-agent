"""Backfill normalized document_fields rows and embeddings from existing documents."""

import logging

from sqlalchemy import select

from document_agent.database.database import SessionLocal
from document_agent.database.db_models import DocumentModel
from document_agent.documents.embedding_generator import get_embedding_generator
from document_agent.repositories.document_field_repository import (
    DocumentFieldRepository,
    build_field_embedding_text,
    format_field_value_text,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def backfill() -> None:
    db = SessionLocal()
    field_repository = DocumentFieldRepository(db=db)
    embedding_generator = get_embedding_generator()

    try:
        documents = list(
            db.scalars(
                select(DocumentModel).where(
                    DocumentModel.status == "completed",
                    DocumentModel.extracted_details.is_not(None),
                )
            ).all()
        )
        logger.info(
            "Found %s completed documents with extracted_details.",
            len(documents),
        )

        total_fields = 0
        for doc in documents:
            fields = (doc.extracted_details or {}).get("fields") or {}
            records = []
            texts = []
            for field_name, field_data in fields.items():
                if not isinstance(field_data, dict):
                    continue
                value = field_data.get("value")
                description = field_data.get("description") or ""
                data_type = field_data.get("data_type") or "unknown"
                page = field_data.get("page")
                evidence = field_data.get("evidence")
                value_text = format_field_value_text(value)
                embed_text = build_field_embedding_text(
                    field_name=field_name,
                    description=description,
                    value_text=value_text,
                    evidence=evidence,
                )
                if not embed_text:
                    continue
                records.append({
                    "field_name": field_name,
                    "description": description,
                    "data_type": data_type,
                    "value_json": value,
                    "value_text": value_text,
                    "page": page,
                    "evidence": evidence,
                })
                texts.append(embed_text)

            if not records:
                continue

            embeddings = embedding_generator.generate_embeddings(texts)
            for record, embedding in zip(records, embeddings):
                record["embedding"] = embedding

            field_repository.replace_for_document(doc.id, records)
            total_fields += len(records)
            logger.info(
                "Indexed %s fields for document %s (%s).",
                len(records),
                doc.id,
                doc.original_name,
            )

        logger.info("Backfill complete. Total indexed fields: %s.", total_fields)
    finally:
        db.close()


if __name__ == "__main__":
    backfill()
