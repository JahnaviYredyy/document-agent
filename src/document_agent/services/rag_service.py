
from sqlalchemy.orm import Session

from document_agent.services.semantic_search import SemanticSearch
from document_agent.services.llm_service import LLMService


class RAGService:
    """Coordinates document retrieval and LLM answer generation."""

    def __init__(self, db: Session):
        self.semantic_search = SemanticSearch(db)
        self.llm_service = LLMService()

    def ask_question(
        self,
        question: str,
        limit: int = 5,
        document_id: str | None = None,
        owner_id: str | None = None,
    ) -> dict:
        """Retrieve relevant chunks and generate an answer."""

        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        if not owner_id:
            raise ValueError("Owner ID is required.")

        # Retrieve only chunks belonging to this user.
        retrieved_chunks = self.semantic_search.search(
            question=question,
            limit=limit,
            document_id=document_id,
            owner_id=owner_id,
        )

        # Generate an answer using Groq.
        answer = self.llm_service.generate_answer(
            question=question,
            retrieved_chunks=retrieved_chunks,
        )

        # Prepare source information.
        sources = [
            {
                "document_id": chunk["document_id"],
                "page_number": chunk["page_number"],
                "chunk_index": chunk["chunk_index"],
                "distance": chunk["distance"],
                "text": chunk["text"],
            }
            for chunk in retrieved_chunks
        ]

        return {
            "question": question,
            "answer": answer,
            "total_sources": len(sources),
            "sources": sources,
        }
