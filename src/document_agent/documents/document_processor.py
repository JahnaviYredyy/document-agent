# Coordinates preprocessing, hybrid topic chunking, and embedding generation.

from document_agent.documents.embedding_generator import get_embedding_generator
from document_agent.documents.text_preprocessor import TextChunker, TextPreprocessor


class DocumentProcessor:
    """Cleans document text, creates topic/row-based chunks, and embeds them."""

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        max_tokens: int = 200,
        overlap_tokens: int = 30,
    ):
        self.preprocessor = TextPreprocessor()
        self.chunker = TextChunker(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            max_tokens=max_tokens,
            overlap_tokens=overlap_tokens,
        )
        self.embedding_generator = get_embedding_generator()

    def process_pages(
        self,
        pages: list[dict],
        document_id: str,
    ) -> list[dict]:
        processed_chunks: list[dict] = []
        topic_paragraphs: list[dict] = []
        per_page_index: dict[int, int] = {}

        def _next_chunk_index(page_number: int) -> int:
            idx = per_page_index.get(page_number, 0)
            per_page_index[page_number] = idx + 1
            return idx

        for page in pages:
            page_number = page.get("page_number") or 1
            csv_rows = page.get("csv_rows")

            # Keep grouped row-wise chunking for CSV files.
            if csv_rows is not None:
                for chunk_text in self.chunker.chunk_csv_rows(csv_rows):
                    processed_chunks.append({
                        "document_id": document_id,
                        "page_number": page_number,
                        "chunk_index": _next_chunk_index(page_number),
                        "topic": "CSV Data",
                        "text": chunk_text,
                    })
                continue

            cleaned_text = self.preprocessor.clean_text(page.get("text", ""))
            if not cleaned_text:
                continue

            extracted = self.chunker.extract_paragraphs(
                text=cleaned_text,
                page_number=page_number,
                file_type=page.get("file_type"),
            )
            topic_paragraphs.extend(extracted)

        # Hybrid topic-based chunking (headings + paragraph embeddings, 0 LLM calls).
        if topic_paragraphs:
            topic_chunks = self.chunker.chunk_hybrid_topics(
                paragraphs=topic_paragraphs,
                embed_fn=self.embedding_generator.generate_embeddings,
            )
            for item in topic_chunks:
                page_number = item["page_number"]
                processed_chunks.append({
                    "document_id": document_id,
                    "page_number": page_number,
                    "chunk_index": _next_chunk_index(page_number),
                    "topic": item.get("topic"),
                    "text": item["text"],
                })

        # Generate embeddings (include topic label when present for stronger recall).
        if processed_chunks:
            texts_to_embed = [
                f"{chunk['topic']}. {chunk['text']}"
                if chunk.get("topic")
                else chunk["text"]
                for chunk in processed_chunks
            ]
            embeddings = self.embedding_generator.generate_embeddings(
                texts_to_embed
            )
            for chunk, embedding in zip(processed_chunks, embeddings):
                chunk["embedding"] = embedding

        return processed_chunks
