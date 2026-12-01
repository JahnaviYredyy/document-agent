# This file manages document information

import json
from dataclasses import asdict
from pathlib import Path

from document_agent.models import Document

class DocumentCatalogue:

    def __init__(self, catalogue_path: Path) -> None:
        self.catalogue_path = catalogue_path

    def load(self) -> list[dict]:
        """Load documents from the JSON catalogue."""

        if not self.catalogue_path.exists():
            return []

        try:
            with self.catalogue_path.open(
                "r",
                encoding="utf-8"
            ) as file:
                documents = json.load(file)

        except json.JSONDecodeError as error:
            raise ValueError(
                f"Catalogue contains invalid JSON: {error}"
            ) from error

        if not isinstance(documents, list):
            raise ValueError("Catalogue must contain a list.")

        if not all(
            isinstance(document, dict)
            for document in documents
        ):
            raise ValueError(
                "Every catalogue entry must be a dictionary."
            )

        return documents

    def save(self, document: Document) -> bool:
        """Save a document if it is not already present."""

        documents = self.load()

        for existing in documents:
            if existing["id"] == document.id:
                print("Duplicate document ID. Skipping save.")
                return False

        documents.append(asdict(document))

        self.catalogue_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with self.catalogue_path.open(
            "w",
            encoding="utf-8"
        ) as file:
            json.dump(
                documents,
                file,
                indent=4
            )

        print("Documents saved to catalogue.")

        return True
