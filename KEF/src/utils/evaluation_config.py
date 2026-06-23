"""Air Canada evaluation source definitions.

Until the Postgres corpus catalog is wired in, the backend exposes one generic
RAG source so the UI and job validators have a stable default.
"""

from __future__ import annotations

from dataclasses import dataclass

DOCUMENT_TYPES: frozenset[str] = frozenset({"air_canada"})


class EvaluationConfigError(Exception):
    """Raised when evaluation source configuration is invalid."""


@dataclass(frozen=True)
class EvaluationSourceDefinition:
    """Definition of a source that can be evaluated."""

    key: str
    label: str
    doc_type: str
    source_type: str = "document"


class EvaluationConfigLoader:
    """In-memory source catalog for the Air Canada RAG migration."""

    def __init__(self, *_args, **_kwargs) -> None:
        self._definitions = {
            "air_canada": EvaluationSourceDefinition(
                key="air_canada",
                label="Air Canada Corpus",
                doc_type="air_canada",
            )
        }

    def get_all(self) -> dict[str, EvaluationSourceDefinition]:
        """Return all configured definitions."""
        return dict(self._definitions)

    def get_sources(self) -> dict[str, EvaluationSourceDefinition]:
        """Return all configured evaluation sources."""
        return self.get_all()

    def get_source(self, key: str) -> EvaluationSourceDefinition | None:
        """Return a definition by key, if present."""
        return self._definitions.get(key)

    def get_all_keys(self) -> list[str]:
        """Return all source keys."""
        return list(self._definitions)

    def get_document_keys(self) -> list[str]:
        """Return RAG document source keys."""
        return [key for key, value in self._definitions.items() if value.source_type == "document"]

    def is_document(self, key: str) -> bool:
        """Check whether a key is a document source."""
        return key in self._definitions


def is_document_type(doc_type: str) -> bool:
    """Check if a doc_type refers to the RAG corpus."""
    return doc_type in DOCUMENT_TYPES
