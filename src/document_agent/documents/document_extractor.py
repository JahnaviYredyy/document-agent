
import json
import logging
import re
from typing import Any

from document_agent.services.llm_service import LLMService


logger = logging.getLogger(__name__)


class DocumentExtractor:
    """Dynamically extracts information from different document types."""

    MAX_TEXT_CHARS = 16000

    EXPECTED_FIELDS = {
        "invoice": [
            "invoice_number",
            "vendor_name",
            "invoice_date",
            "total_amount",
        ],
        "resume": [
            "candidate_name",
            "email",
            "skills",
            "education",
            "work_experience",
        ],
        "bank_statement": [
            "account_holder",
            "bank_name",
            "statement_period",
            "opening_balance",
            "closing_balance",
        ],
        "agreement": [
            "agreement_title",
            "parties",
            "agreement_date",
            "important_terms",
        ],
        "textbook": [
            "book_title",
            "author",
            "subject",
            "chapter_titles",
        ],
        "unknown": [],
    }

    SUPPORTED_TYPES = set(EXPECTED_FIELDS.keys())

    def __init__(self):
        self.llm_service = LLMService()

    @staticmethod
    def _normalize_text(text: str) -> str:
        """Normalize whitespace and case for evidence comparison."""
        return " ".join(text.casefold().split())

    @staticmethod
    def _is_empty(value: Any) -> bool:
        """Check whether an extracted value is empty."""
        if value is None:
            return True

        if isinstance(value, str):
            return not value.strip()

        if isinstance(value, (list, dict)):
            return not value

        return False

    @staticmethod
    def _get_page_texts(document_text: str) -> dict[int, str]:
        """
        Extract page text using explicit [PAGE n] markers.

        Pages without explicit markers are not assigned page numbers.
        """

        page_pattern = re.compile(
            r"\[PAGE\s+(\d+)\]\s*",
            re.IGNORECASE,
        )

        matches = list(page_pattern.finditer(document_text))
        page_texts = {}

        for index, match in enumerate(matches):
            page_number = int(match.group(1))

            start = match.end()

            end = (
                matches[index + 1].start()
                if index + 1 < len(matches)
                else len(document_text)
            )

            page_texts[page_number] = document_text[start:end]

        return page_texts

    def _validate_evidence(
        self,
        evidence: Any,
        page: Any,
        document_text: str,
        page_texts: dict[int, str],
    ) -> tuple[str | None, int | None]:
        """
        Keep evidence and page numbers only when supported
        by the supplied document text.
        """

        if not isinstance(evidence, str) or not evidence.strip():
            return None, None

        normalized_evidence = self._normalize_text(evidence)

        if not normalized_evidence:
            return None, None

        # If a page is supplied, verify evidence on that page.
        if isinstance(page, int) and not isinstance(page, bool):
            actual_page_text = page_texts.get(page)

            if actual_page_text is not None:
                normalized_page = self._normalize_text(
                    actual_page_text
                )

                if normalized_evidence in normalized_page:
                    return evidence, page

                return None, None

        # Otherwise, verify evidence somewhere in the document.
        normalized_document = self._normalize_text(document_text)

        if normalized_evidence in normalized_document:
            return evidence, None

        return None, None

    def extract(
        self,
        document_text: str,
        document_type: str,
    ) -> dict[str, Any]:
        """
        Dynamically discover and extract important document information.

        Returns extracted fields, verified supporting evidence
        and missing expected fields.
        """

        if not document_text or not document_text.strip():
            raise ValueError("Document text cannot be empty.")

        if document_type not in self.SUPPORTED_TYPES:
            raise ValueError(
                f"Unsupported document type: {document_type}"
            )

        text_to_process = document_text[:self.MAX_TEXT_CHARS]

        expected_fields = self.EXPECTED_FIELDS[document_type]

        prompt = f"""
You are an intelligent document information extraction system.

Document type: {document_type}

Discover and extract all important information available
in the document.

IMPORTANT INSTRUCTIONS:

1. Discover fields dynamically. Do not restrict extraction
   to the expected fields.
2. Include additional useful information.
3. Use meaningful snake_case field names.
4. Extract only information supported by the document.
5. Never invent, assume or calculate missing information.
6. For every field provide:
   - value: extracted information
   - page: page number if explicitly identifiable, otherwise null
   - evidence: exact supporting text from the document
7. Do not invent page numbers or evidence.
8. Include missing expected fields in missing_expected_fields.
9. Do not include unsupported field values.
10. Preserve dates, amounts and identifiers accurately.

Expected fields to check:
{json.dumps(expected_fields)}

Return ONLY valid JSON:

{{
    "fields": {{
        "field_name": {{
            "value": "extracted value",
            "page": null,
            "evidence": "exact supporting text"
        }}
    }},
    "missing_expected_fields": []
}}

Document content:

{text_to_process}
"""

        try:
            response = self.llm_service.client.chat.completions.create(
                model=self.llm_service.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a careful document information "
                            "extraction system. Extract accurately. "
                            "Never invent missing values or evidence. "
                            "Return valid JSON only."
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                temperature=0,
                max_tokens=2000,
            )

            result = response.choices[0].message.content

            if not result:
                raise ValueError("LLM returned an empty response.")

            # Remove optional Markdown JSON fences.
            result = re.sub(
                r"^```(?:json)?\s*|\s*```$",
                "",
                result.strip(),
                flags=re.IGNORECASE,
            )

            extracted_data = json.loads(result)

            if not isinstance(extracted_data, dict):
                raise ValueError(
                    "Extraction response must be a JSON object."
                )

            fields = extracted_data.get("fields")

            if not isinstance(fields, dict):
                raise ValueError(
                    "Extraction response has invalid fields."
                )

            page_texts = self._get_page_texts(text_to_process)

            validated_fields = {}

            for field_name, field_data in fields.items():

                if not isinstance(field_name, str):
                    continue

                # Only accept meaningful snake_case field names.
                if not re.fullmatch(
                    r"[a-z][a-z0-9_]*",
                    field_name,
                ):
                    continue

                if not isinstance(field_data, dict):
                    continue

                if "value" not in field_data:
                    continue

                value = field_data["value"]

                if self._is_empty(value):
                    continue

                evidence, page = self._validate_evidence(
                    evidence=field_data.get("evidence"),
                    page=field_data.get("page"),
                    document_text=text_to_process,
                    page_texts=page_texts,
                )

                validated_fields[field_name] = {
                    "value": value,
                    "page": page,
                    "evidence": evidence,
                }

            # Recalculate missing expected fields ourselves.
            missing_fields = [
                field
                for field in expected_fields
                if (
                    field not in validated_fields
                    or self._is_empty(
                        validated_fields[field]["value"]
                    )
                )
            ]

            return {
                "fields": validated_fields,
                "missing_expected_fields": missing_fields,
            }

        except Exception:
            logger.exception(
                "Information extraction failed for document type: %s",
                document_type,
            )
            raise
