
import json
import logging
import re

from document_agent.services.llm_service import LLMService


logger = logging.getLogger(__name__)


class DocumentClassifier:
    """Identifies the type of an uploaded document using an LLM."""

    SUPPORTED_TYPES = {
        "invoice",
        "resume",
        "bank_statement",
        "agreement",
        "textbook",
        "unknown",
    }

    MAX_TEXT_CHARS = 12000

    def __init__(self):
        self.llm_service = LLMService()

    def classify(self, document_text: str) -> str:
        """
        Identify the document type from its extracted text.

        Returns one supported document type.
        Raises an exception if classification fails.
        """

        if not document_text or not document_text.strip():
            return "unknown"

        prompt = f"""
You are a document classification system.

Identify the primary type of the document using its content.

Supported document types:
- invoice
- resume
- bank_statement
- agreement
- textbook
- unknown

Rules:
1. Classify based on document content, not its filename.
2. Return unknown if the document does not clearly match a supported type.
3. Do not guess.
4. Return only valid JSON in this format:

{{
    "document_type": "invoice"
}}

Document text:
{document_text[:self.MAX_TEXT_CHARS]}
"""

        try:
            response = self.llm_service.client.chat.completions.create(
                model=self.llm_service.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You classify documents accurately. "
                            "Return only valid JSON without Markdown fences."
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                temperature=0,
                max_tokens=100,
            )

            result = response.choices[0].message.content

            if not result:
                raise ValueError(
                    "The classification model returned an empty response."
                )

            # Remove optional Markdown JSON fences.
            result = re.sub(
                r"^```(?:json)?\s*|\s*```$",
                "",
                result.strip(),
                flags=re.IGNORECASE,
            )

            parsed_result = json.loads(result)

            if not isinstance(parsed_result, dict):
                raise ValueError(
                    "Classification response must be a JSON object."
                )

            document_type = parsed_result.get("document_type")

            if (
                not isinstance(document_type, str)
                or document_type not in self.SUPPORTED_TYPES
            ):
                raise ValueError(
                    f"Invalid document type returned: {document_type}"
                )

            return document_type

        except Exception:
            logger.exception("Document classification failed.")
            raise
