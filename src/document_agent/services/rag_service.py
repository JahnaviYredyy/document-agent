# This file is used when we execute the ask endpoint.

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from document_agent.database.db_models import DocumentModel
from document_agent.services.llm_service import LLMService
from document_agent.services.semantic_search import SemanticSearch
from document_agent.services.structured_search import StructuredSearch


class RAGService:
    """Runs hybrid multi-document retrieval directly and answers in 1 LLM call."""

    DEFAULT_LIMIT = 5
    MAX_LIMIT = 20

    def __init__(self, db: Session):
        self.db = db
        self.semantic_search = SemanticSearch(db)
        self.structured_search = StructuredSearch(db)
        self.llm_service = LLMService()

    def _resolve_document_ids(
        self,
        locked_document_id: str | None,
        requested_ids: list[str] | None,
    ) -> tuple[str | None, list[str] | None]:
        """Respect a caller-locked document_id while allowing doc filters."""
        if locked_document_id:
            return locked_document_id, None
        return None, requested_ids or None

    @staticmethod
    def _normalize_for_match(text: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()

    def _match_mentioned_documents(
        self,
        question: str,
        user_documents: list[dict],
    ) -> list[str] | None:
        """
        Detect if the question explicitly names one or more user files (0 LLM calls).
        Returns matched document IDs, or None to search across all documents.
        """
        normalized_q = f" {self._normalize_for_match(question)} "
        matched_ids = []

        for doc in user_documents:
            name = doc.get("name") or ""
            lower_name = name.lower()
            stem = re.sub(r"\.[^.]+$", "", name)
            normalized_stem = self._normalize_for_match(stem)
            if len(normalized_stem) < 4:
                continue

            words = normalized_stem.split()
            is_specific_name = (
                len(words) >= 2
                or any(ch.isdigit() for ch in normalized_stem)
                or (len(lower_name) >= 5 and lower_name in question.lower())
            )
            if not is_specific_name:
                continue

            if (
                f" {normalized_stem} " in normalized_q
                or lower_name in question.lower()
            ):
                matched_ids.append(doc["id"])

        return matched_ids or None

    def _list_user_documents(
        self,
        owner_id: str,
        document_id: str | None = None,
    ) -> list[dict]:
        """Return compact inventory of this user's completed documents."""
        statement = (
            select(
                DocumentModel.id,
                DocumentModel.original_name,
                DocumentModel.document_type,
            )
            .where(
                DocumentModel.owner_id == owner_id,
                DocumentModel.status == "completed",
            )
            .order_by(DocumentModel.imported_at.desc())
            .limit(LLMService.MAX_TOOL_LIST_DOCS)
        )
        if document_id:
            statement = statement.where(DocumentModel.id == document_id)
        rows = self.db.execute(statement).all()
        return [
            {
                "id": row.id,
                "name": row.original_name,
                "type": row.document_type,
            }
            for row in rows
        ]

    def ask_question(
        self,
        question: str,
        limit: int = DEFAULT_LIMIT,
        document_id: str | None = None,
        owner_id: str | None = None,
    ) -> dict:
        """
        Retrieve text and structured evidence directly in Python (0 LLM calls),
        then synthesize one combined answer in a single Groq API call.
        """
        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        if not owner_id:
            raise ValueError("Owner ID is required.")

        if limit < 1 or limit > self.MAX_LIMIT:
            raise ValueError(f"Limit must be between 1 and {self.MAX_LIMIT}.")

        question = question.strip()

        # Fetch this user's completed document inventory (0 LLM calls).
        user_documents = self._list_user_documents(
            owner_id=owner_id,
            document_id=document_id,
        )

        # Narrow to explicitly named documents only when matched; else check all docs.
        mentioned_ids = (
            None
            if document_id
            else self._match_mentioned_documents(question, user_documents)
        )
        single_id, multi_ids = self._resolve_document_ids(
            document_id,
            mentioned_ids,
        )

        # Run BOTH hybrid searches directly (0 LLM calls).
        retrieved_chunks = self.semantic_search.search(
            question=question,
            limit=limit,
            document_id=single_id,
            document_ids=multi_ids,
            owner_id=owner_id,
        )
        retrieved_structured = self.structured_search.search(
            question=question,
            document_id=single_id,
            document_ids=multi_ids,
            owner_id=owner_id,
        )

        # Generate the final answer in 1 API call (or 0 if no evidence matched).
        result = self.llm_service.answer_question(
            question=question,
            retrieved_chunks=retrieved_chunks,
            retrieved_structured=retrieved_structured,
            user_documents=user_documents,
        )

        final_chunks = result["retrieved_chunks"]
        final_structured = result["retrieved_structured"]

        sources = [
            {
                "document_id": chunk["document_id"],
                "document_name": chunk["document_name"],
                "page_number": chunk["page_number"],
                "chunk_index": chunk["chunk_index"],
                "topic": chunk.get("topic"),
                "distance": chunk["distance"],
                "text": chunk["text"],
            }
            for chunk in final_chunks
        ]

        structured_sources = [
            {
                "document_id": document["document_id"],
                "document_name": document["document_name"],
                "document_type": document["document_type"],
                "fields": document["fields"],
            }
            for document in final_structured
        ]

        return {
            "question": question,
            "answer": result["answer"],
            "total_sources": len(sources),
            "sources": sources,
            "total_structured_sources": len(structured_sources),
            "structured_sources": structured_sources,
        }
