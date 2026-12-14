#This file coordinate preprocessing,chunking and embedding generation
from document_agent.documents.text_preprocessor import TextPreprocessor,TextChunker
from document_agent.documents.embedding_generator import EmbeddingGenerator

class DocumentProcessor:
    """Cleans document text, creates chunks,and generates embeddings for those chunks."""

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200
    ):
        self.preprocessor = TextPreprocessor()

        self.chunker = TextChunker(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

        self.embedding_generator = EmbeddingGenerator()

    def process_pages(
        self,
        pages: list[dict],
        document_id: str
    ) -> list[dict]:

        processed_chunks = []

        # Clean and chunk each page.
        for page in pages:

            page_number = page.get("page_number")
            page_text = page.get("text", "")

            cleaned_text = self.preprocessor.clean_text(
                page_text
            )

            if not cleaned_text:
                continue

            chunks = self.chunker.chunk_text(cleaned_text)

            for chunk_index, chunk in enumerate(chunks):

                processed_chunks.append({
                    "document_id": document_id,
                    "page_number": page_number,
                    "chunk_index": chunk_index,
                    "text": chunk
                })

        # Generate embeddings for all chunks.
        if processed_chunks:

            texts = [
                chunk["text"]
                for chunk in processed_chunks
            ]

            embeddings = self.embedding_generator.generate_embeddings(
                texts
            )

            # Attach each embedding to its chunk.
            for chunk, embedding in zip(
                processed_chunks,
                embeddings
            ):
                chunk["embedding"] = embedding

        return processed_chunks
