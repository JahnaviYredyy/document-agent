
# This file performs hybrid search across documents.
# It combines semantic search and keyword search.

from sqlalchemy import select,func
from sqlalchemy.orm import Session

from document_agent.documents.embedding_generator import EmbeddingGenerator
from document_agent.database.document_chunk import DocumentChunk
from document_agent.database.db_models import DocumentModel


class SemanticSearch:
    """Find relevant chunks across all documents belonging to a user."""

    MAX_LIMIT = 20
    DEFAULT_LIMIT = 5
    FINAL_RESULT_LIMIT = 5

    def __init__(self, db: Session):
        self.db = db
        self.embedding_generator = EmbeddingGenerator()

    def search(
        self,
        question: str,
        limit: int = DEFAULT_LIMIT,
        document_id: str | None = None,
        owner_id: str | None = None,
    ) -> list[dict]:

        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        if not owner_id:
            raise ValueError("Owner ID is required for semantic search.")

        if limit < 1 or limit > self.MAX_LIMIT:
            raise ValueError(
                f"Limit must be between 1 and {self.MAX_LIMIT}."
            )

        clean_question = question.strip()

        # Generate question embedding.
        question_embedding = (
            self.embedding_generator.generate_embedding(
                clean_question
            )
        )

        # Calculate cosine distance.
        distance = DocumentChunk.embedding.cosine_distance(
            question_embedding
        )

        # Common filters: only search the current user's documents.
        filters = [
            DocumentModel.owner_id == owner_id
        ]

        if document_id:
            filters.append(
                DocumentChunk.document_id == document_id
            )

        # -----------------------------------------
        # 1. Semantic Search: Global top-K chunks
        # -----------------------------------------

        semantic_query = (
            select(
                DocumentChunk,
                DocumentModel.original_name,
                distance.label("distance"),
            )
            .join(
                DocumentModel,
                DocumentChunk.document_id == DocumentModel.id,
            )
            .where(*filters)
            .order_by(distance)
            .limit(limit)
        )

        semantic_results = self.db.execute(
            semantic_query
        ).all()

        
        # -----------------------------------------
        # 2. Keyword Search: Rank by relevance
        # -----------------------------------------

        search_query = func.websearch_to_tsquery(
            "english",
            clean_question
        )

        keyword_rank = func.ts_rank(
            func.to_tsvector(
                "english",
                DocumentChunk.text
            ),
            search_query
        )

        keyword_query = (
            select(
                DocumentChunk,
                DocumentModel.original_name,
            )
            .join(
                DocumentModel,
                DocumentChunk.document_id == DocumentModel.id,
            )
            .where(
                *filters,
                func.to_tsvector(
                    "english",
                    DocumentChunk.text
                ).op("@@")(search_query),
            )
            .order_by(keyword_rank.desc())
            .limit(limit)
        )

        keyword_results = self.db.execute(
            keyword_query
        ).all()


        
        # -----------------------------------------
        # 3. Combine results using RRF
        # -----------------------------------------

        combined_results = {}

        RRF_K = 60

        # Process semantic results.
        for rank, (chunk, document_name, distance_value) in enumerate(
            semantic_results,
            start=1,
        ):
            combined_results[chunk.id] = {
                "document_id": chunk.document_id,
                "document_name": document_name,
                "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
                "distance": float(distance_value),
                "search_type": "semantic",
                "semantic_rank": rank,
                "keyword_rank": None,
                "rrf_score": 1 / (RRF_K + rank),
            }

        # Process keyword results.
        for rank, (chunk, document_name) in enumerate(
            keyword_results,
            start=1,
        ):
            keyword_score = 1 / (RRF_K + rank)

            if chunk.id not in combined_results:

                combined_results[chunk.id] = {
                    "document_id": chunk.document_id,
                    "document_name": document_name,
                    "page_number": chunk.page_number,
                    "chunk_index": chunk.chunk_index,
                    "text": chunk.text,
                    "distance": None,
                    "search_type": "keyword",
                    "semantic_rank": None,
                    "keyword_rank": rank,
                    "rrf_score": keyword_score,
                }

            else:
                combined_results[chunk.id]["search_type"] = "hybrid"
                combined_results[chunk.id]["keyword_rank"] = rank
                combined_results[chunk.id]["rrf_score"] += keyword_score

        # Sort by combined relevance score.
        ranked_results = sorted(
            combined_results.values(),
            key=lambda item: item["rrf_score"],
            reverse=True,
        )

        return ranked_results[:self.FINAL_RESULT_LIMIT]
