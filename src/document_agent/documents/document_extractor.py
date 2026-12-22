
import json
import logging
import re
import unicodedata
from typing import Any

from document_agent.services.llm_service import LLMService


logger = logging.getLogger(__name__)


class DocumentExtractor:
    """Dynamically extracts information from different document types."""

    MAX_TEXT_CHARS = 16000
    MAX_OUTPUT_TOKENS = 4000
    MAX_FIELDS = 25

    EXPECTED_FIELDS = {
        "invoice": [
            "invoice_number",
            "vendor_name",
            "invoice_date",
            "due_date",
            "total_amount",
            "taxable_amount",
            "cgst",
            "sgst",
            "igst",
            "gstin",
            "hsn_code",
            "quantity",
            "payment_terms",
        ],
        "resume": [
            "candidate_name",
            "email",
            "phone",
            "location",
            "skills",
            "education",
            "work_experience",
            "certifications",
            "projects",
        ],
        "bank_statement": [
            "account_holder",
            "bank_name",
            "account_number",
            "statement_period",
            "opening_balance",
            "closing_balance",
            "debit_total",
            "credit_total",
        ],
        "agreement": [
            "agreement_title",
            "parties",
            "agreement_date",
            "effective_date",
            "expiry_date",
            "important_terms",
            "obligations",
            "termination_clause",
        ],
        "textbook": [
            "book_title",
            "author",
            "publisher",
            "publication_year",
            "subject",
            "chapter_titles",
            "topics",
        ],
        "unknown": [],
    }

    SUPPORTED_TYPES = set(EXPECTED_FIELDS.keys())

    def __init__(self):
        self.llm_service = LLMService()

    # ---------------------------------------------------------
    # TEXT NORMALIZATION
    # ---------------------------------------------------------

    @staticmethod
    def _normalize_text(text: str) -> str:
        """
        Normalize text for evidence comparison.

        Handles:
        - Uppercase/lowercase differences
        - Unicode formatting differences
        - Punctuation differences
        - Extra whitespace
        """

        if not isinstance(text, str):
            return ""

        text = unicodedata.normalize("NFKC", text)
        text = text.casefold()

        # Remove punctuation and symbols while retaining letters
        # and numbers.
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
        """
        Prepare document text within the character limit.

        When page markers exist, distribute the available character
        budget across pages instead of taking only the first pages.
        """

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

        # Reserve some space for page markers.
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

        # Enforce the hard character limit.
        prepared_text = prepared_text[:self.MAX_TEXT_CHARS]

        logger.warning(
            "Document text exceeded the extraction limit. "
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
        """
        Validate evidence against the document.

        Evidence is retained only when its normalized text can
        be found in the document.

        A page number is retained only when evidence is found
        on that specific page.
        """

        if not isinstance(evidence, str) or not evidence.strip():
            return None, None

        normalized_evidence = self._normalize_text(evidence)

        if not normalized_evidence:
            return None, None

        # If a valid page number is provided, check that page first.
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

                # Evidence is not supported by the claimed page.
                return None, None

        # If the page is unavailable or invalid, check the full text.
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
        document_type: str,
    ) -> dict[str, Any]:
        """
        Dynamically discover and extract important document information.

        Returns extracted fields, supporting evidence and missing fields.
        """

        if not isinstance(document_text, str) or not document_text.strip():
            raise ValueError("Document text cannot be empty.")

        if document_type not in self.SUPPORTED_TYPES:
            raise ValueError(
                f"Unsupported document type: {document_type}"
            )

        # Prepare text without automatically discarding all later pages.
        text_to_process, was_truncated = self._prepare_document_text(
            document_text
        )

        expected_fields = self.EXPECTED_FIELDS[document_type]

        prompt = f"""
You are an intelligent document information extraction system.

Document type: {document_type}

Your task is to discover and extract useful information from the
provided document.

IMPORTANT INSTRUCTIONS:

1. Discover fields dynamically. Do not restrict extraction to expected fields.
2. Check all expected fields listed below.
3. Include additional useful information when available.
4. Use meaningful snake_case field names.
5. Extract only information supported by the document.
6. Never invent, assume or calculate missing information.
7. Preserve amounts, dates, identifiers and names accurately.
8. Do not confuse taxable amount with total invoice amount.
9. Do not confuse opening balance with closing balance.
10. For every extracted field provide:
    - value: extracted information
    - page: page number if identifiable, otherwise null
    - evidence: exact supporting text from the document
11. Do not invent page numbers or evidence.
12. Evidence must support the extracted value.
13. Keep evidence concise.
14. Avoid duplicate or repetitive fields.
15. Extract no more than {self.MAX_FIELDS} useful fields.
16. If a value cannot be reliably identified, omit that field.
17. Do not calculate totals or derive values that are not explicitly present.
18. For lists, preserve the individual items where appropriate.
19. Do not return empty strings, null values or empty objects as extracted values.

Expected fields to check:

{json.dumps(expected_fields)}

Return a valid JSON object in this exact structure:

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
                            "Return a valid JSON object only."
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
                    "the output token limit was reached "
                    f"({self.MAX_OUTPUT_TOKENS} tokens)."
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
                    "LLM returned invalid JSON during document "
                    "information extraction."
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

                # Validate field names.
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

                # Validate field structure.
                if not isinstance(field_data, dict):
                    continue

                if "value" not in field_data:
                    continue

                value = field_data["value"]

                if self._is_empty(value):
                    continue

                # Validate page and evidence.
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

                # Preserve the existing database/API structure.
                # Unverified values remain available, but their
                # evidence and page are not presented as verified.
                validated_fields[field_name] = {
                    "value": value,
                    "page": page,
                    "evidence": evidence,
                }

            # Calculate missing expected fields from validated results.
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

            logger.info(
                "Document extraction completed. "
                "Type: %s, extracted fields: %s, "
                "verified evidence: %s, unverified evidence: %s, "
                "missing expected fields: %s, input truncated: %s",
                document_type,
                len(validated_fields),
                verified_count,
                unverified_count,
                len(missing_fields),
                was_truncated,
            )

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
