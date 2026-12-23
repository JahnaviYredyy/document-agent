"""Hybrid semantic + full-text search over normalized extracted document fields."""

import os
from typing import Any

from sqlalchemy import Text, cast, func, select
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.orm import Session

from document_agent.database.db_models import DocumentModel
from document_agent.database.document_field import DocumentField
from document_agent.documents.embedding_generator import get_embedding_generator


class StructuredSearch:
    """Search a user's extracted document fields without hardcoded keywords."""

    DEFAULT_DOC_LIMIT = 8
    MAX_DOC_LIMIT = 20
    MAX_FIELDS_PER_DOCUMENT = 5
    CANDIDATE_LIMIT = 60
    MAX_DISTANCE = float(os.getenv("STRUCTURED_MAX_DISTANCE", "0.75"))
    FTS_CONFIG = os.getenv("SEARCH_FTS_CONFIG", "simple")
    RRF_K = 60

    def __init__(self, db: Session):
        self.db = db
        self.embedding_generator = get_embedding_generator()

    def _top_fields(self, order_by, conditions, per_document: int):
        """Return (field_id, score) rows, best first, capped per document."""
        ranked = (
            select(
                DocumentField.id.label("id"),
                order_by.label("score"),
                func.row_number()
                .over(partition_by=DocumentField.document_id, order_by=order_by)
                .label("doc_rank"),
            )
            .join(DocumentModel, DocumentField.document_id == DocumentModel.id)
            .where(*conditions)
            .subquery()
        )
        query = (
            select(ranked.c.id, ranked.c.score)
            .where(ranked.c.doc_rank <= per_document)
            .order_by(ranked.c.score)
            .limit(self.CANDIDATE_LIMIT)
        )
        return self.db.execute(query).all()

    def search(
        self,
        question: str,
        owner_id: str,
        document_id: str | None = None,
        document_ids: list[str] | None = None,
        limit: int = DEFAULT_DOC_LIMIT,
    ) -> list[dict[str, Any]]:
        """
        Retrieve relevant extracted fields across the user's completed documents.

        Uses pgvector cosine similarity + configurable PostgreSQL full-text search
        fused with Reciprocal Rank Fusion (RRF), ranked by relevance and diversified
        across documents.
        """
        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")
        if not owner_id:
            raise ValueError("Owner ID is required for structured search.")

        doc_limit = max(1, min(limit, self.MAX_DOC_LIMIT))
        question = question.strip()

        filters = [
            DocumentModel.owner_id == owner_id,
            DocumentModel.status == "completed",
        ]

        target_ids = [doc_id for doc_id in (document_ids or []) if doc_id]
        if document_id:
            filters.append(DocumentField.document_id == document_id)
            per_document = self.CANDIDATE_LIMIT
        elif target_ids:
            filters.append(DocumentField.document_id.in_(target_ids))
            per_document = (
                self.CANDIDATE_LIMIT
                if len(target_ids) == 1
                else self.MAX_FIELDS_PER_DOCUMENT
            )
        else:
            per_document = self.MAX_FIELDS_PER_DOCUMENT

        # 1. Semantic similarity over field name, description, value, and evidence.
        distance = DocumentField.embedding.cosine_distance(
            self.embedding_generator.generate_embedding(question)
        )
        semantic = self._top_fields(
            distance,
            [*filters, distance <= self.MAX_DISTANCE],
            per_document,
        )

        # 2. Full-text search over dynamic field metadata and values.
        searchable_text = func.concat_ws(
            " ",
            func.replace(DocumentField.field_name, "_", " "),
            DocumentField.description,
            DocumentField.value_text,
            func.coalesce(DocumentField.evidence, ""),
        )
        ts_query = cast(
            func.replace(
                cast(func.plainto_tsquery(self.FTS_CONFIG, question), Text),
                "&",
                "|",
            ),
            TSQUERY,
        )
        ts_vector = func.to_tsvector(self.FTS_CONFIG, searchable_text)
        keyword = self._top_fields(
            -func.ts_rank(ts_vector, ts_query),
            [*filters, ts_vector.op("@@")(ts_query)],
            per_document,
        )

        # 3. Fuse semantic and full-text rankings with RRF.
        scores: dict[str, dict[str, Any]] = {}
        for kind, rows in (("semantic", semantic), ("keyword", keyword)):
            for rank, (field_id, score) in enumerate(rows, start=1):
                item = scores.setdefault(
                    field_id,
                    {
                        "distance": None,
                        "semantic_rank": None,
                        "keyword_rank": None,
                        "rrf_score": 0.0,
                    },
                )
                item[f"{kind}_rank"] = rank
                item["rrf_score"] += 1 / (self.RRF_K + rank)
                if kind == "semantic":
                    item["distance"] = float(score)

        if not scores:
            return []

        rows = self.db.execute(
            select(
                DocumentField,
                DocumentModel.original_name,
                DocumentModel.document_type,
            )
            .join(DocumentModel, DocumentField.document_id == DocumentModel.id)
            .where(DocumentField.id.in_(scores), *filters)
        ).all()

        rows.sort(
            key=lambda row: scores[row[0].id]["rrf_score"],
            reverse=True,
        )

        # 4. Group matched fields per document, keeping best docs first.
        grouped: dict[str, dict[str, Any]] = {}
        for field_row, document_name, document_type in rows:
            meta = scores[field_row.id]
            doc_entry = grouped.get(field_row.document_id)
            if doc_entry is None:
                if len(grouped) >= doc_limit:
                    continue
                doc_entry = {
                    "document_id": field_row.document_id,
                    "document_name": document_name,
                    "document_type": document_type,
                    "score": meta["rrf_score"],
                    "fields": {},
                }
                grouped[field_row.document_id] = doc_entry
            elif len(doc_entry["fields"]) >= per_document:
                continue

            if meta["rrf_score"] > doc_entry["score"]:
                doc_entry["score"] = meta["rrf_score"]

            if meta["semantic_rank"] and meta["keyword_rank"]:
                search_type = "hybrid"
            else:
                search_type = "semantic" if meta["semantic_rank"] else "keyword"

            doc_entry["fields"][field_row.field_name] = {
                "value": field_row.value_json,
                "description": field_row.description,
                "data_type": field_row.data_type,
                "page": field_row.page,
                "evidence": field_row.evidence,
                "search_type": search_type,
                "distance": meta["distance"],
                "rrf_score": meta["rrf_score"],
            }

        results = list(grouped.values())
        results.sort(key=lambda doc: doc["score"], reverse=True)
        return results
