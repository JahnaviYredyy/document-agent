
import re
from typing import Any

from sqlalchemy.orm import Session

from document_agent.documents.repository import DocumentRepository


class StructuredSearch:
    """Search extracted document fields belonging to a user."""

    # Alternative words users may use for extracted field names.
    FIELD_KEYWORDS = {
        "invoice_number": {
            "invoice", "number", "invoice number", "bill number",
            "reference", "reference number",
        },
        "vendor_name": {
            "vendor", "supplier", "seller", "company", "issuer",
        },
        "invoice_date": {
            "invoice date", "bill date", "issue date", "date",
        },
        "total_amount": {
            "amount", "total", "cost", "price", "payment",
            "invoice cost", "grand total", "payable", "total amount",
        },
        "candidate_name": {
            "candidate", "applicant", "person", "name",
        },
        "email": {
            "email", "email address", "mail",
        },
        "skills": {
            "skill", "skills", "technical skills", "technologies",
        },
        "education": {
            "education", "qualification", "degree", "academic",
        },
        "work_experience": {
            "experience", "employment", "work history", "job history",
        },
        "account_holder": {
            "account holder", "customer", "account name",
        },
        "bank_name": {
            "bank", "bank name", "financial institution",
        },
        "statement_period": {
            "statement period", "period", "date range",
        },
        "opening_balance": {
            "opening balance", "starting balance", "beginning balance",
        },
        "closing_balance": {
            "closing balance", "ending balance", "final balance",
        },
        "agreement_title": {
            "agreement", "contract", "agreement title",
        },
        "parties": {
            "parties", "participants", "contracting parties",
        },
        "agreement_date": {
            "agreement date", "contract date", "signing date",
        },
        "important_terms": {
            "terms", "conditions", "clauses", "obligations",
        },
    }

    STOP_WORDS = {
        "what", "which", "where", "when", "who", "how",
        "is", "are", "was", "were", "the", "a", "an",
        "in", "on", "of", "for", "to", "from", "my",
        "me", "show", "find", "tell", "give", "get",
        "please", "and", "or", "does", "do", "this",
        "that", "document", "documents", "uploaded",
    }

    def __init__(self, db: Session):
        self.db = db
        self.document_repository = DocumentRepository(session=db)

    @staticmethod
    def normalize_text(value: Any) -> str:
        """Normalize text for case-insensitive keyword matching."""

        text = str(value).lower().replace("_", " ")
        return re.sub(r"[^a-z0-9]+", " ", text).strip()

    def get_question_keywords(self, question: str) -> set[str]:
        """Extract meaningful words from the user's question."""

        words = self.normalize_text(question).split()

        return {
            word
            for word in words
            if len(word) > 1 and word not in self.STOP_WORDS
        }

    def field_matches(
        self,
        question_keywords: set[str],
        field_name: str,
        field_data: dict[str, Any],
    ) -> bool:
        """Check whether a question is relevant to an extracted field."""

        normalized_field_name = self.normalize_text(field_name)

        # Include the field name and its alternative keywords.
        field_keywords = set(normalized_field_name.split())

        aliases = self.FIELD_KEYWORDS.get(field_name, set())

        for alias in aliases:
            field_keywords.update(self.normalize_text(alias).split())

        # Also consider the extracted value and supporting evidence.
        value = field_data.get("value", "")
        evidence = field_data.get("evidence", "")

        field_content = self.normalize_text(
            f"{value} {evidence}"
        )

        content_keywords = set(field_content.split())

        searchable_keywords = field_keywords | content_keywords

        return bool(question_keywords & searchable_keywords)

    def search(
        self,
        question: str,
        owner_id: str,
        document_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Retrieve structured information from the user's documents.

        Searches all completed documents by default.
        Restricts retrieval to one document when document_id is supplied.
        """

        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        if not owner_id:
            raise ValueError(
                "Owner ID is required for structured search."
            )

        documents = self.document_repository.get_document_intelligence(
            owner_id=owner_id,
            document_id=document_id,
        )

        if not documents:
            return []

        question_keywords = self.get_question_keywords(question)

        if not question_keywords:
            return []

        results = []

        for document in documents:

            extracted_details = document.get("extracted_details") or {}
            fields = extracted_details.get("fields", {})

            matching_fields = {}

            for field_name, field_data in fields.items():

                if not isinstance(field_data, dict):
                    continue

                if self.field_matches(
                    question_keywords=question_keywords,
                    field_name=field_name,
                    field_data=field_data,
                ):
                    matching_fields[field_name] = field_data

            if matching_fields:
                results.append({
                    "document_id": document["document_id"],
                    "document_name": document["document_name"],
                    "document_type": document["document_type"],
                    "fields": matching_fields,
                })

        return results
