#This file converts the text into numerical vectors using Sentence transformer library
from functools import lru_cache

from sentence_transformers import SentenceTransformer


class EmbeddingGenerator:
    """Converts document text into numerical embeddings using a Sentence Transformer model."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    ):
        self.model = SentenceTransformer(model_name)

    def generate_embedding(self, text: str) -> list[float]:
        """Generate an embedding for a single text."""

        if not text or not text.strip():
            raise ValueError("Text cannot be empty.")

        embedding = self.model.encode(
            text,
            convert_to_numpy=True
        )

        return embedding.tolist()

    def generate_embeddings(
        self,
        texts: list[str]
    ) -> list[list[float]]:
        """
        Generate embeddings for multiple text chunks.
        """

        if not texts:
            return []

        if any(not text or not text.strip() for text in texts):
            raise ValueError(
                "All texts must contain non-empty content."
            )

        embeddings = self.model.encode(
            texts,
            convert_to_numpy=True
        )

        return embeddings.tolist()


@lru_cache(maxsize=1)
def get_embedding_generator(
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
) -> EmbeddingGenerator:
    """Return a cached EmbeddingGenerator instance to avoid reloading the model."""
    return EmbeddingGenerator(model_name=model_name)