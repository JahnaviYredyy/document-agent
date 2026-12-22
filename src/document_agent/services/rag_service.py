
# This file is used when we execute the ask endpoint.

from sqlalchemy.orm import Session

from document_agent.services.semantic_search import SemanticSearch
from document_agent.services.structured_search import StructuredSearch
from document_agent.services.llm_service import LLMService


class RAGService:
    """Coordinates structured search, semantic search and LLM answers."""

    DEFAULT_LIMIT = 5
    MAX_LIMIT = 20

    def __init__(self, db: Session):
        self.semantic_search = SemanticSearch(db)
        self.structured_search = StructuredSearch(db)
        self.llm_service = LLMService()

    def ask_question(
        self,
        question: str,
        limit: int = DEFAULT_LIMIT,
        document_id: str | None = None,
        owner_id: str | None = None,
    ) -> dict:
        """Retrieve user-specific information and generate an answer."""

        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        if not owner_id:
            raise ValueError("Owner ID is required.")

        if limit < 1 or limit > self.MAX_LIMIT:
            raise ValueError(
                f"Limit must be between 1 and {self.MAX_LIMIT}."
            )

        question = question.strip()

        # Search original document text.
        def search_documents(search_query: str) -> list[dict]:
            return self.semantic_search.search(
                question=search_query,
                limit=limit,
                document_id=document_id,
                owner_id=owner_id,
            )

        # Search extracted structured fields.
        def search_extracted_fields(search_query: str) -> list[dict]:
            return self.structured_search.search(
                question=search_query,
                document_id=document_id,
                owner_id=owner_id,
            )

        # Let the LLM choose the appropriate retrieval tool.
        agent_result = self.llm_service.run_agent(
            question=question,
            search_documents=search_documents,
            search_extracted_fields=search_extracted_fields,
        )

        retrieved_chunks = agent_result["retrieved_chunks"]
        retrieved_structured = agent_result["retrieved_structured"]

        # Format original text sources.
        sources = [
            {
                "document_id": chunk["document_id"],
                "document_name": chunk["document_name"],
                "page_number": chunk["page_number"],
                "chunk_index": chunk["chunk_index"],
                "distance": chunk["distance"],
                "text": chunk["text"],
            }
            for chunk in retrieved_chunks
        ]

        # Format structured extraction sources.
        structured_sources = [
            {
                "document_id": document["document_id"],
                "document_name": document["document_name"],
                "document_type": document["document_type"],
                "fields": document["fields"],
            }
            for document in retrieved_structured
        ]

        return {
            "question": question,
            "answer": agent_result["answer"],
            "total_sources": len(sources),
            "sources": sources,
            "total_structured_sources": len(structured_sources),
            "structured_sources": structured_sources,
        }
