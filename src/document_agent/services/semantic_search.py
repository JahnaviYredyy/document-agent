# This file performs hybrid search (semantic + keyword + RRF) across documents.

from sqlalchemy import Text, cast, func, select
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.orm import Session

from document_agent.documents.embedding_generator import EmbeddingGenerator
from document_agent.database.document_chunk import DocumentChunk
from document_agent.database.db_models import DocumentModel


class SemanticSearch:
    """Find relevant chunks across all documents belonging to a user."""

    MAX_LIMIT = 20
    DEFAULT_LIMIT = 5
    CANDIDATE_LIMIT = 40    # chunks considered by each search
    MAX_PER_DOCUMENT = 3    # when searching across all documents
    MAX_DISTANCE = 0.8      # semantic matches weaker than this are dropped
    RRF_K = 60

    def __init__(self, db: Session):
        self.db = db
        self.embedding_generator = EmbeddingGenerator()

    def _top_chunks(self, order_by, conditions, per_document):
        """Return (chunk_id, score) rows, best first, capped per document."""
        ranked = (
            select(
                DocumentChunk.id.label("id"),
                order_by.label("score"),
                func.row_number()
                .over(partition_by=DocumentChunk.document_id, order_by=order_by)
                .label("doc_rank"),
            )
            .join(DocumentModel, DocumentChunk.document_id == DocumentModel.id)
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
        limit: int = DEFAULT_LIMIT,
        document_id: str | None = None,
        
    ) -> list[dict]:

        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")
        if not owner_id:
            raise ValueError("Owner ID is required for semantic search.")
        if limit < 1 or limit > self.MAX_LIMIT:
            raise ValueError(f"Limit must be between 1 and {self.MAX_LIMIT}.")

        question = question.strip()

        filters = [DocumentModel.owner_id == owner_id]
        if document_id:
            filters.append(DocumentChunk.document_id == document_id)
            per_document = self.CANDIDATE_LIMIT
        else:
            per_document = self.MAX_PER_DOCUMENT

        # 1. Semantic search, best chunks within each document.
        distance = DocumentChunk.embedding.cosine_distance(
            self.embedding_generator.generate_embedding(question)
        )
        semantic = self._top_chunks(
            distance, [*filters, distance <= self.MAX_DISTANCE], per_document
        )

        # 2. Keyword search, matching ANY of the words (OR instead of AND).
        ts_query = cast(
            func.replace(
                cast(func.plainto_tsquery("english", question), Text), "&", "|"
            ),
            TSQUERY,
        )
        ts_vector = func.to_tsvector("english", DocumentChunk.text)
        keyword = self._top_chunks(
            -func.ts_rank(ts_vector, ts_query),
            [*filters, ts_vector.op("@@")(ts_query)],
            per_document,
        )

        # 3. Combine with RRF.
        results = {}
        for kind, rows in (("semantic", semantic), ("keyword", keyword)):
            for rank, (chunk_id, score) in enumerate(rows, start=1):
                item = results.setdefault(chunk_id, {
                    "distance": None,
                    "semantic_rank": None,
                    "keyword_rank": None,
                    "rrf_score": 0.0,
                })
                item[f"{kind}_rank"] = rank
                item["rrf_score"] += 1 / (self.RRF_K + rank)
                if kind == "semantic":
                    item["distance"] = float(score)

        if not results:
            return []

        rows = self.db.execute(
            select(DocumentChunk, DocumentModel.original_name)
            .join(DocumentModel, DocumentChunk.document_id == DocumentModel.id)
            .where(DocumentChunk.id.in_(results), *filters)
        ).all()

        # 4. Take the best overall, without letting one document fill every slot.
        rows.sort(key=lambda row: results[row[0].id]["rrf_score"], reverse=True)

        final, per_doc_count = [], {}
        for chunk, document_name in rows:
            count = per_doc_count.get(chunk.document_id, 0)
            if count >= per_document:
                continue
            per_doc_count[chunk.document_id] = count + 1

            item = results[chunk.id]
            if item["semantic_rank"] and item["keyword_rank"]:
                search_type = "hybrid"
            else:
                search_type = "semantic" if item["semantic_rank"] else "keyword"

            final.append({
                "document_id": chunk.document_id,
                "document_name": document_name,
                "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
                "search_type": search_type,
                **item,
            })
            if len(final) == limit:
                break

        return final