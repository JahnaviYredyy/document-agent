
import json
import logging
import re
import unicodedata
from typing import Any

from document_agent.services.llm_service import LLMService


logger = logging.getLogger(__name__)


class DocumentExtractor:
    """Dynamically discovers and extracts information from documents."""

    MAX_TEXT_CHARS = 16000
    MAX_OUTPUT_TOKENS = 4000
    MAX_FIELDS = 25

    def __init__(self):
        self.llm_service = LLMService()

    # ---------------------------------------------------------
    # TEXT NORMALIZATION
    # ---------------------------------------------------------

    @staticmethod
    def _normalize_text(text: str) -> str:
        """Normalize text for evidence comparison."""

        if not isinstance(text, str):
            return ""

        text = unicodedata.normalize("NFKC", text)
        text = text.casefold()

        text = "".join(
            character
            if character.isalnum() or character.isspace()
            else " "
            for character in text
        )

        return " ".join(text.split())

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

    # ---------------------------------------------------------
    # PAGE HANDLING
    # ---------------------------------------------------------

    @staticmethod
    def _get_page_texts(document_text: str) -> dict[int, str]:
        """Extract page text using explicit [PAGE n] markers."""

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

    def _prepare_document_text(
        self,
        document_text: str,
    ) -> tuple[str, bool]:
        """Prepare document text within the character limit."""

        if len(document_text) <= self.MAX_TEXT_CHARS:
            return document_text, False

        page_texts = self._get_page_texts(document_text)

        if not page_texts:
            logger.warning(
                "Document has no page markers. "
                "Using the first %s characters.",
                self.MAX_TEXT_CHARS,
            )

            return document_text[:self.MAX_TEXT_CHARS], True

        page_numbers = sorted(page_texts)

        marker_budget = len(page_numbers) * 15

        available_chars = max(
            0,
            self.MAX_TEXT_CHARS - marker_budget,
        )

        per_page_budget = max(
            1,
            available_chars // len(page_numbers),
        )

        selected_pages = []

        for page_number in page_numbers:
            page_text = page_texts[page_number]

            selected_pages.append(
                f"[PAGE {page_number}]\n"
                f"{page_text[:per_page_budget]}"
            )

        prepared_text = "\n\n".join(selected_pages)
        prepared_text = prepared_text[:self.MAX_TEXT_CHARS]

        logger.warning(
            "Document text exceeded extraction limit. "
            "Original characters: %s, processed characters: %s, "
            "pages: %s",
            len(document_text),
            len(prepared_text),
            len(page_numbers),
        )

        return prepared_text, True

    # ---------------------------------------------------------
    # EVIDENCE VALIDATION
    # ---------------------------------------------------------

    def _validate_evidence(
        self,
        evidence: Any,
        page: Any,
        document_text: str,
        page_texts: dict[int, str],
    ) -> tuple[str | None, int | None]:
        """Validate evidence against the actual document text."""

        if not isinstance(evidence, str) or not evidence.strip():
            return None, None

        normalized_evidence = self._normalize_text(evidence)

        if not normalized_evidence:
            return None, None

        if (
            isinstance(page, int)
            and not isinstance(page, bool)
            and page > 0
        ):
            actual_page_text = page_texts.get(page)

            if actual_page_text is not None:
                normalized_page = self._normalize_text(
                    actual_page_text
                )

                if normalized_evidence in normalized_page:
                    return evidence, page

                return None, None

        normalized_document = self._normalize_text(document_text)

        if normalized_evidence in normalized_document:
            return evidence, None

        return None, None

    # ---------------------------------------------------------
    # RESPONSE CLEANING
    # ---------------------------------------------------------

    @staticmethod
    def _clean_json_response(result: str) -> str:
        """Remove optional Markdown JSON fences."""

        result = result.strip()

        result = re.sub(
            r"^```(?:json)?\s*",
            "",
            result,
            flags=re.IGNORECASE,
        )

        result = re.sub(
            r"\s*```$",
            "",
            result,
        )

        return result.strip()

    # ---------------------------------------------------------
    # EXTRACTION
    # ---------------------------------------------------------

    def extract(
        self,
        document_text: str,
        document_type: str = "unknown",
    ) -> dict[str, Any]:
        """
        Discover and extract useful fields from any document.

        Field names and descriptions are generated dynamically
        from the actual document content.
        """

        if not isinstance(document_text, str) or not document_text.strip():
            raise ValueError("Document text cannot be empty.")

        if not isinstance(document_type, str):
            document_type = "unknown"

        document_type = document_type.strip() or "unknown"

        text_to_process, was_truncated = self._prepare_document_text(
            document_text
        )

        prompt = f"""
You are an intelligent and general-purpose document
information extraction system.

The document may belong to ANY category or domain.

Document type information, if available:
{document_type}

Your task is to understand the actual document content and
dynamically discover the useful information contained in it.

IMPORTANT INSTRUCTIONS:

1. Discover fields from the document itself.
2. Do not use a predefined list of document types or fields.
3. Do not assume that the document belongs to a familiar category.
4. Identify the important information that a user might want
   to search for later.
5. Generate meaningful field names using snake_case.
6. Generate a short description explaining what each field means.
7. Identify the appropriate data type for each field.
8. Extract only information supported by the document.
9. Never invent, assume or guess missing information.
10. Preserve names, amounts, dates, identifiers and other values accurately.
11. Do not confuse similar values, such as subtotal and final total.
12. For every extracted field provide:
    - value: actual extracted information
    - description: meaning of the field
    - data_type: string, number, date, boolean, list or object
    - page: page number if identifiable, otherwise null
    - evidence: exact supporting text from the document
13. Evidence must support the extracted value.
14. Do not invent evidence or page numbers.
15. Keep evidence concise.
16. Avoid duplicate or repetitive fields.
17. Extract no more than {self.MAX_FIELDS} useful fields.
18. If a value cannot be reliably identified, omit that field.
19. Do not calculate totals or derive values that are not
    explicitly present.
20. Preserve individual items in lists where appropriate.
21. Do not return empty values.
22. Prioritize useful information over insignificant formatting details.
23. When multiple labels appear on one line and multiple values appear on
    the next line (columnar/table layout), match each value positionally to
    its label above it; never combine adjacent column values into one field.

Return a valid JSON object using exactly this structure:

{{
    "fields": {{
        "field_name": {{
            "value": "extracted value",
            "description": "What this field represents",
            "data_type": "string",
            "page": null,
            "evidence": "Exact supporting text"
        }}
    }}
}}

If no useful information can be extracted, return:

{{
    "fields": {{}}
}}

DOCUMENT CONTENT:

{text_to_process}
"""

        try:
            response = self.llm_service.client.chat.completions.create(
                model=self.llm_service.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a general-purpose document "
                            "information extraction system. "
                            "Discover fields from actual document content. "
                            "Never invent values, descriptions or evidence. "
                            "Return valid JSON only."
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                temperature=0,
                max_completion_tokens=self.MAX_OUTPUT_TOKENS,
                response_format={"type": "json_object"},
                reasoning_format="hidden",
                reasoning_effort="low",
            )

            if not response.choices:
                raise ValueError(
                    "LLM returned no extraction choices."
                )

            choice = response.choices[0]
            result = choice.message.content
            finish_reason = choice.finish_reason

            if not result:
                raise ValueError(
                    "LLM returned an empty extraction response."
                )

            if finish_reason == "length":
                raise ValueError(
                    "LLM extraction response was truncated because "
                    "the output token limit was reached."
                )

            result = self._clean_json_response(result)

            try:
                extracted_data = json.loads(result)

            except json.JSONDecodeError as exc:
                logger.error(
                    "LLM returned invalid JSON. "
                    "Document type: %s, response length: %s, "
                    "finish reason: %s, error: %s",
                    document_type,
                    len(result),
                    finish_reason,
                    exc,
                )

                raise ValueError(
                    "LLM returned invalid JSON during extraction."
                ) from exc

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

            verified_count = 0
            unverified_count = 0

            for field_name, field_data in fields.items():

                if len(validated_fields) >= self.MAX_FIELDS:
                    logger.warning(
                        "Maximum extracted field limit reached: %s",
                        self.MAX_FIELDS,
                    )
                    break

                if not isinstance(field_name, str):
                    continue

                if not re.fullmatch(
                    r"[a-z][a-z0-9_]*",
                    field_name,
                ):
                    logger.warning(
                        "Skipping invalid extracted field name: %s",
                        field_name,
                    )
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

                if evidence is not None:
                    verified_count += 1
                else:
                    unverified_count += 1

                description = field_data.get("description")

                if not isinstance(description, str):
                    description = ""

                data_type = field_data.get("data_type")

                if not isinstance(data_type, str):
                    data_type = "unknown"

                validated_fields[field_name] = {
                    "value": value,
                    "description": description,
                    "data_type": data_type,
                    "page": page,
                    "evidence": evidence,
                }

            logger.info(
                "Dynamic extraction completed. "
                "Document type: %s, extracted fields: %s, "
                "verified evidence: %s, unverified evidence: %s, "
                "input truncated: %s",
                document_type,
                len(validated_fields),
                verified_count,
                unverified_count,
                was_truncated,
            )

            return {
                "fields": validated_fields,

                # Kept temporarily for compatibility with the
                # existing API and frontend.
                "missing_expected_fields": [],
            }

        except Exception:
            logger.exception(
                "Information extraction failed for document type: %s",
                document_type,
            )
            raise
