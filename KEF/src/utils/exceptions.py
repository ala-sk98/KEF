"""Shared exception types for the Air Canada RAG Evaluation Framework."""

from __future__ import annotations


class ConfigurationError(RuntimeError):
    """Raised when required configuration is missing or invalid.

    Use this for fail-fast scenarios where an orchestrator or pipeline
    cannot proceed without the given configuration (e.g., YAML config files
    that are missing or empty).
    """
