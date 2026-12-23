import json
import logging
import re

from document_agent.services.llm_service import LLMService

logger = logging.getLogger(__name__)


class DocumentClassifier:
    """Identifies the type of an uploaded document using an LLM."""

    MAX_TEXT_CHARS = 12000
    MAX_TYPE_LENGTH = 50
    TYPE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,49}$")

    def __init__(self):
        self.llm_service = LLMService()

    @classmethod
    def _normalize_document_type(cls, raw_type: str) -> str:
        """Normalize a returned document type into short snake_case."""
        normalized = raw_type.strip().lower()
        normalized = re.sub(r"[^a-z0-9]+", "_", normalized).strip("_")
        normalized = normalized[: cls.MAX_TYPE_LENGTH].strip("_")

        if not normalized or not cls.TYPE_PATTERN.fullmatch(normalized):
            return "unknown"

        return normalized

    def classify(self, document_text: str) -> str:
        """
        Identify the document type from its extracted text.

        Returns a concise snake_case category name (or "unknown").
        """
        if not document_text or not document_text.strip():
            return "unknown"

        prompt = f"""
Identify the primary document category from its content (not its filename).
Return a concise lowercase snake_case category name (1 to 3 words, max 50 chars).
Examples (not a restricted list): invoice, purchase_order, resume,
bank_statement, agreement, employee_handbook, security_policy,
product_catalog, receipt, report, textbook.
Use "unknown" only if the content is genuinely unclear.

Return only valid JSON:
{{"document_type": "category_name"}}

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
                max_tokens=80,
            )

            result = response.choices[0].message.content
            if not result:
                raise ValueError(
                    "The classification model returned an empty response."
                )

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
            if not isinstance(document_type, str):
                raise ValueError(
                    f"Invalid document type returned: {document_type}"
                )

            return self._normalize_document_type(document_type)

        except Exception:
            logger.exception("Document classification failed.")
            raise
