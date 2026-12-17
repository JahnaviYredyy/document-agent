#this file is used when we execute ask endpoint

from sqlalchemy.orm import Session

from document_agent.services.semantic_search import SemanticSearch
from document_agent.services.llm_service import LLMService


class RAGService:
    """Coordinates document retrieval and LLM answer generation."""

    DEFAULT_LIMIT = 5
    MAX_LIMIT = 20
   

    def __init__(self, db: Session):
        self.semantic_search = SemanticSearch(db)
        self.llm_service = LLMService()

    def ask_question(
        self,
        question: str,
        limit: int = DEFAULT_LIMIT,
        document_id: str | None = None,
        owner_id: str | None = None,
    ) -> dict:
        """Retrieve relevant user-specific chunks and generate an answer."""

        # Validate question.
        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        # Validate authenticated user.
        if not owner_id:
            raise ValueError("Owner ID is required.")

        # Validate Top-K limit.
        if limit < 1 or limit > self.MAX_LIMIT:
            raise ValueError(
                f"Limit must be between 1 and {self.MAX_LIMIT}."
            )

        # Retrieve Top-K relevant chunks.
        retrieved_chunks = self.semantic_search.search(
            question=question.strip(),
            limit=limit,
            document_id=document_id,
            owner_id=owner_id,
        )

        # Handle empty retrieval results.
        if not retrieved_chunks:
            return {
                "question": question,
                "answer": (
                    "I could not find relevant information "
                    "in your uploaded documents."
                ),
                "total_sources": 0,
                "sources": [],
            }

        #  Generate answer using Groq.
        answer = self.llm_service.generate_answer(
            question=question.strip(),
            retrieved_chunks=retrieved_chunks,
        )

        # Prepare source information.
        sources = [
            {
                "document_id": chunk["document_id"],
                "document_name":chunk["document_name"],
                "page_number": chunk["page_number"],
                "chunk_index": chunk["chunk_index"],
                "distance": chunk["distance"],
                "text": chunk["text"],
            }
            for chunk in retrieved_chunks
        ]

        #  Return final response.
        return {
            "question": question,
            "answer": answer,
            "total_sources": len(sources),
            "sources": sources,
        }
