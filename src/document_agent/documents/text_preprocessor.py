# This file cleans and chunks extracted document text.
import math
import os
import re
from typing import Callable


class TextPreprocessor:
    """Cleans extracted document text."""

    def clean_text(self, text: str) -> str:
        """Normalize extracted text while preserving meaningful line breaks."""
        if not text:
            return ""
        # Normalize Windows and Mac line endings.
        text = text.replace("\r\n", "\n")
        text = text.replace("\r", "\n")

        # Remove null characters.
        text = text.replace("\x00", "")

        # Replace tabs with spaces.
        text = text.replace("\t", " ")

        # Remove unnecessary spaces within lines.
        lines = [
            re.sub(r" +", " ", line).strip()
            for line in text.split("\n")
        ]

        # Remove excessive consecutive blank lines.
        cleaned_lines = []
        previous_blank = False

        for line in lines:
            is_blank = not line

            if is_blank and previous_blank:
                continue

            cleaned_lines.append(line)
            previous_blank = is_blank

        return "\n".join(cleaned_lines).strip()


class TextChunker:
    """Divides cleaned documents into topic-based, CSV row-wise, or fixed chunks."""

    MARKDOWN_HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*#*$")
    NUMBERED_HEADING_RE = re.compile(
        r"^(?:(?:section|chapter|article|part)\s+\d+[\w.]*\s*[:.\-]?\s+\S.*"
        r"|\d+(?:\.\d+)*[.)]?\s+[A-Za-z]\S.*)$",
        re.IGNORECASE,
    )
    SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        max_tokens: int = 200,
        overlap_tokens: int = 30,
        similarity_threshold: float | None = None,
    ):
        if chunk_size <= 0:
            raise ValueError("Chunk size must be positive")
        if chunk_overlap < 0:
            raise ValueError("Chunk overlap cannot be negative")
        if chunk_overlap >= chunk_size:
            raise ValueError("Chunk overlap must be smaller than chunk size")
        if max_tokens <= 0:
            raise ValueError("Max tokens must be positive")
        if overlap_tokens < 0 or overlap_tokens >= max_tokens:
            raise ValueError("Overlap tokens must be >= 0 and < max_tokens")

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.max_tokens = max_tokens
        self.overlap_tokens = overlap_tokens
        self.similarity_threshold = (
            float(os.getenv("SEMANTIC_TOPIC_THRESHOLD", "0.50"))
            if similarity_threshold is None
            else similarity_threshold
        )

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Estimate token count roughly (~4 chars per token)."""
        return max(1, len(text) // 4) if text else 0

    @staticmethod
    def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot / (norm_a * norm_b)

    @classmethod
    def detect_heading(
        cls,
        line: str,
        file_type: str | None = None,
    ) -> str | None:
        """Return cleaned heading text if a line looks like a heading, else None."""
        stripped = line.strip()
        if not stripped:
            return None

        # 1. Explicit Markdown heading.
        md_match = cls.MARKDOWN_HEADING_RE.match(stripped)
        if md_match:
            return md_match.group(1).strip()[:120]

        # Skip table rows or overly long lines.
        if "|" in stripped or len(stripped) > 90:
            return None

        words = stripped.split()
        if not words or len(words) > 12:
            return None

        # Skip obvious sentence endings.
        if stripped.endswith((".", ",", ";")):
            return None

        # 2. Markdown files rely primarily on explicit `#` headings.
        if file_type == ".md":
            return None

        # 3. Short label ending with a colon (e.g. "Payment Terms:").
        if (
            stripped.endswith(":")
            and len(stripped) <= 70
            and len(words) <= 8
            and stripped[0].isalpha()
        ):
            return stripped[:-1].strip()[:120]

        # 4. Numbered section heading (e.g. "1. Leave Policy", "Section 3: Terms").
        if cls.NUMBERED_HEADING_RE.match(stripped) and len(words) <= 10:
            return stripped[:120]

        # 5. Short ALL-CAPS heading (e.g. "TERMINATION CLAUSE").
        letters = [ch for ch in stripped if ch.isalpha()]
        if (
            len(letters) >= 3
            and len(words) <= 10
            and len(stripped) <= 80
            and (sum(1 for ch in letters if ch.isupper()) / len(letters)) >= 0.85
        ):
            return stripped[:120]

        return None

    def _split_oversized_paragraph(
        self,
        text: str,
        max_chars: int,
    ) -> list[str]:
        """Split a huge paragraph into sentence groups so topic shifts still surface."""
        if len(text) <= max_chars:
            return [text]

        sentences = [
            s.strip()
            for s in self.SENTENCE_SPLIT_RE.split(text)
            if s.strip()
        ]
        if len(sentences) <= 1:
            return [text]

        # Keep individual sentences when splitting an oversized block for embeddings.
        return sentences

    def extract_paragraphs(
        self,
        text: str,
        page_number: int,
        file_type: str | None = None,
    ) -> list[dict]:
        """Extract ordered paragraphs and heading markers preserving page numbers."""
        if not text or not text.strip():
            return []

        items: list[dict] = []
        body_lines: list[str] = []
        max_chars = self.max_tokens * 4

        def _flush_body() -> None:
            if not body_lines:
                return
            block = "\n".join(body_lines).strip()
            body_lines.clear()
            if not block:
                return
            if self._is_markdown_table_block(block):
                items.append({
                    "text": block,
                    "page_number": page_number,
                    "is_heading": False,
                    "heading": None,
                })
                return
            for part in self._split_oversized_paragraph(block, max_chars):
                items.append({
                    "text": part,
                    "page_number": page_number,
                    "is_heading": False,
                    "heading": None,
                })

        for line in text.split("\n"):
            if not line.strip():
                _flush_body()
                continue

            heading = self.detect_heading(line, file_type=file_type)
            if heading:
                _flush_body()
                items.append({
                    "text": heading,
                    "page_number": page_number,
                    "is_heading": True,
                    "heading": heading,
                })
                continue

            body_lines.append(line.strip())

        _flush_body()
        return items

    def _tail_overlap(self, text: str, overlap_chars: int) -> str:
        """Return a clean word/sentence-boundary trailing overlap snippet."""
        if overlap_chars <= 0 or not text:
            return ""
        if len(text) <= overlap_chars:
            return text.strip()
        snippet = text[-overlap_chars:]
        space_idx = snippet.find(" ")
        if space_idx != -1 and space_idx < len(snippet) - 1:
            snippet = snippet[space_idx + 1 :]
        return snippet.strip()

    def _split_markdown_table(
        self,
        table_text: str,
        topic: str | None,
        page_number: int,
    ) -> list[dict]:
        """Split a Markdown table by whole rows while repeating its header."""
        lines = [line for line in table_text.split("\n") if line.strip()]
        if len(lines) < 3:
            return [{
                "text": table_text.strip(),
                "topic": topic,
                "page_number": page_number,
            }]

        max_chars = self.max_tokens * 4
        header_lines = lines[:2]
        header_block = "\n".join(header_lines)
        data_rows = lines[2:]

        chunks: list[dict] = []
        current = list(header_lines)
        current_len = len(header_block)

        for row in data_rows:
            added = 1 + len(row)
            if len(current) > 2 and current_len + added > max_chars:
                chunks.append({
                    "text": "\n".join(current),
                    "topic": topic,
                    "page_number": page_number,
                })
                current = list(header_lines) + [row]
                current_len = len(header_block) + added
            else:
                current.append(row)
                current_len += added

        if len(current) > 2:
            chunks.append({
                "text": "\n".join(current),
                "topic": topic,
                "page_number": page_number,
            })

        return chunks

    @staticmethod
    def _is_markdown_table_block(text: str) -> bool:
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        if len(lines) < 3:
            return False
        if not (lines[0].startswith("|") and lines[0].endswith("|")):
            return False
        return "---" in lines[1] and lines[1].startswith("|")

    def _split_section_into_chunks(
        self,
        paragraphs: list[str],
        topic: str | None,
        page_number: int,
    ) -> list[dict]:
        """Split one topic section into chunks bounded by max_tokens + small overlap."""
        max_chars = self.max_tokens * 4
        overlap_chars = self.overlap_tokens * 4
        chunks: list[dict] = []

        current_parts: list[str] = []
        current_len = 0

        def _flush() -> str:
            nonlocal current_parts, current_len
            combined = "\n\n".join(current_parts).strip()
            current_parts = []
            current_len = 0
            if combined:
                chunks.append({
                    "text": combined,
                    "topic": topic,
                    "page_number": page_number,
                })
            return combined

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            # Keep Markdown tables intact by whole rows with repeated headers.
            if self._is_markdown_table_block(para):
                if current_parts:
                    _flush()
                chunks.extend(
                    self._split_markdown_table(para, topic, page_number)
                )
                continue

            # If a single paragraph exceeds max_chars, slice it safely with overlap.
            if len(para) > max_chars:
                if current_parts:
                    _flush()
                fallback_chunker = TextChunker(
                    chunk_size=max_chars,
                    chunk_overlap=min(overlap_chars, max_chars - 1),
                )
                for piece in fallback_chunker.chunk_text(para):
                    chunks.append({
                        "text": piece,
                        "topic": topic,
                        "page_number": page_number,
                    })
                continue

            added_len = len(para) + (2 if current_parts else 0)
            if current_parts and current_len + added_len > max_chars:
                previous_text = _flush()
                overlap = self._tail_overlap(previous_text, overlap_chars)
                if overlap and len(overlap) + 2 + len(para) <= max_chars:
                    current_parts = [overlap, para]
                    current_len = len(overlap) + 2 + len(para)
                else:
                    current_parts = [para]
                    current_len = len(para)
            else:
                current_parts.append(para)
                current_len += added_len

        if current_parts:
            _flush()

        return chunks

    def chunk_hybrid_topics(
        self,
        paragraphs: list[dict],
        embed_fn: Callable[[list[str]], list[list[float]]],
    ) -> list[dict]:
        """
        Group paragraphs into topic sections using headings + paragraph embeddings,
        then split large sections using max_tokens and a small overlap.

        Preserves exact page_number and topic label for every chunk.
        """
        if not paragraphs:
            return []

        # Collect body paragraphs that need embeddings for semantic shift detection.
        body_indices = [
            idx for idx, item in enumerate(paragraphs) if not item.get("is_heading")
        ]
        if not body_indices:
            return []

        body_embeddings: dict[int, list[float]] = {}
        if len(body_indices) > 1:
            texts = [paragraphs[idx]["text"] for idx in body_indices]
            vectors = embed_fn(texts)
            for idx, vec in zip(body_indices, vectors):
                body_embeddings[idx] = vec

        # Build contiguous topic sections keeping page_number accurate.
        sections: list[dict] = []
        current_topic: str | None = None
        current_section: dict | None = None
        prev_body_idx: int | None = None

        for idx, item in enumerate(paragraphs):
            if item.get("is_heading"):
                current_topic = item.get("heading") or item.get("text")
                if current_section and current_section["paragraphs"]:
                    sections.append(current_section)
                current_section = None
                prev_body_idx = None
                continue

            page_number = item["page_number"]
            text = item["text"]

            start_new = False
            if current_section is None:
                start_new = True
            elif current_section["page_number"] != page_number:
                # Keep exact page_number per chunk while inheriting current_topic.
                start_new = True
            elif prev_body_idx is not None and idx in body_embeddings:
                sim = self._cosine_similarity(
                    body_embeddings[prev_body_idx],
                    body_embeddings[idx],
                )
                if sim < self.similarity_threshold:
                    start_new = True

            if start_new:
                if current_section and current_section["paragraphs"]:
                    sections.append(current_section)
                current_section = {
                    "topic": current_topic,
                    "page_number": page_number,
                    "paragraphs": [text],
                }
            else:
                current_section["paragraphs"].append(text)

            prev_body_idx = idx

        if current_section and current_section["paragraphs"]:
            sections.append(current_section)

        # Split oversized sections cleanly with max_tokens and small overlap.
        final_chunks: list[dict] = []
        for section in sections:
            final_chunks.extend(
                self._split_section_into_chunks(
                    paragraphs=section["paragraphs"],
                    topic=section["topic"],
                    page_number=section["page_number"],
                )
            )

        return final_chunks

    def chunk_text(self, text: str) -> list[str]:
        """Split text into chunks with character overlap."""
        if not text or not text.strip():
            return []

        chunks = []
        start = 0

        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            # Prefer ending at a paragraph or word boundary.
            if end < len(text):
                boundary = text.rfind("\n", start + self.chunk_overlap + 1, end)
                if boundary == -1 or boundary <= start:
                    boundary = text.rfind(" ", start + self.chunk_overlap + 1, end)
                if boundary > start:
                    end = boundary

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)

            if end >= len(text):
                break

            start = max(start + 1, end - self.chunk_overlap)

        return chunks

    @staticmethod
    def _clean_csv_cell(value: str) -> str:
        """Flatten cell text to one line without null characters."""
        text = str(value).replace("\x00", "")
        return re.sub(r"\s+", " ", text).strip()

    def chunk_csv_rows(
        self,
        rows: list[dict[str, str]],
        chunk_size: int = 800,
    ) -> list[str]:
        """Group whole CSV rows into chunks, repeating column headers on each chunk."""
        if not rows:
            return []

        if chunk_size <= 0:
            raise ValueError("Chunk size must be positive")

        headers = [self._clean_csv_cell(header) for header in rows[0].keys()]
        raw_headers = list(rows[0].keys())
        header_line = f"Columns: {' | '.join(headers)}"

        chunks: list[str] = []
        current_lines: list[str] = [header_line]
        current_len = len(header_line)

        for row_number, row in enumerate(rows, start=1):
            values = [
                self._clean_csv_cell(row.get(header, ""))
                for header in raw_headers
            ]
            row_line = f"Row {row_number}: {' | '.join(values)}"

            # Start a new chunk if adding this whole row would exceed chunk_size.
            added_len = 1 + len(row_line)
            if len(current_lines) > 1 and current_len + added_len > chunk_size:
                chunks.append("\n".join(current_lines))
                current_lines = [header_line, row_line]
                current_len = len(header_line) + added_len
            else:
                current_lines.append(row_line)
                current_len += added_len

        if len(current_lines) > 1:
            chunks.append("\n".join(current_lines))

        return chunks
