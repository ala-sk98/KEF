"""Configuration endpoints."""

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import SecretStr

from src.api.concurrency import ConcurrencyLimiter
from src.api.dependencies import get_concurrency_limiter, get_storage
from src.job_platform.storage import StorageBackend
from src.utils.config import secret_is_configured, settings

router = APIRouter(prefix="/api/v1/config", tags=["config"])

_OVERRIDES_PATH = "config/overrides.json"

# Sections to expose via GET /config, mapped to settings field names.
_CONFIG_SECTIONS: dict[str, list[str]] = {
    "models": [
        "DEFAULT_MODEL",
        "FALLBACK_MODEL",
        "DEFAULT_EMBEDDING_MODEL",
        "DEFAULT_TEMPERATURE",
        "LLM_JUDGE_TEMPERATURE",
        "LLM_JUDGE_MODEL",
        "LLM_JUDGE_MAX_OUTPUT_TOKENS",
        "OPENAI_MODEL",
        "OPENAI_REASONING_EFFORT",
        "OPENAI_MAX_OUTPUT_TOKENS",
        "CHAI_AGENT_BASE_URL",
        "CHAI_AGENT_ANSWER_URL",
        "CHAI_AGENT_ANSWER_MODEL",
    ],
    "batch": [
        "DEFAULT_BATCH_SIZE",
        "EVALUATION_BATCH_SIZE",
        "SEMANTIC_EVAL_BATCH_SIZE",
        "LLM_JUDGE_BATCH_SIZE",
        "DEFAULT_BATCH_DELAY",
    ],
    "concurrency": [
        "MAX_CONCURRENT_QA_GENERATION",
        "MAX_CONCURRENT_EVALUATION",
        "DEFAULT_MAX_CONCURRENCY",
    ],
    "quality_thresholds": [
        "OVERALL_QUALITY_THRESHOLD",
        "MIN_QUALITY_THRESHOLD",
        "HIGH_QUALITY_THRESHOLD",
        "MIN_QUESTION_CLARITY",
        "MIN_QUESTION_RELEVANCE",
        "MIN_ANSWER_QUALITY",
        "MIN_ANSWER_ACCURACY",
        "MIN_ANSWER_COMPLETENESS",
        "MIN_DOCUMENT_RELEVANCE",
        "MIN_SEMANTIC_SIMILARITY",
    ],
    "score_weights": [
        "SCORE_WEIGHT_GROUNDEDNESS",
        "SCORE_WEIGHT_ANSWER_QUALITY",
        "SCORE_WEIGHT_SOURCE_DOCUMENT_RECALL",
    ],
}

_REDACTED = "**********"


def _build_config_response(storage: StorageBackend) -> dict[str, Any]:
    """Build the config response, merging overrides and redacting secrets."""
    # Load persisted overrides if they exist
    overrides: dict[str, Any] = {}
    if storage.file_exists(_OVERRIDES_PATH):
        overrides = storage.read_json(_OVERRIDES_PATH)

    result: dict[str, Any] = {}
    for section, fields in _CONFIG_SECTIONS.items():
        section_data: dict[str, Any] = {}
        section_overrides = overrides.get(section, {})
        for field_name in fields:
            value = (
                section_overrides.get(field_name)
                if field_name in section_overrides
                else getattr(settings, field_name, None)
            )
            if isinstance(value, SecretStr):
                value = _REDACTED
            section_data[field_name] = value
        result[section] = section_data

    result["corpus"] = {
        "RAG_CORPUS_DATABASE_URL_CONFIGURED": secret_is_configured(settings.RAG_CORPUS_DATABASE_URL),
        "RAG_CORPUS_TABLE": settings.RAG_CORPUS_TABLE,
    }

    return result


@router.get("")
def get_config(storage: StorageBackend = Depends(get_storage)) -> dict[str, Any]:
    """Get current configuration with secret redaction."""
    return _build_config_response(storage)


@router.put("")
def put_config(
    body: dict[str, Any],
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, Any]:
    """Update configuration overrides. Null values remove the override."""
    # Load existing overrides
    overrides: dict[str, Any] = {}
    if storage.file_exists(_OVERRIDES_PATH):
        overrides = storage.read_json(_OVERRIDES_PATH)

    # Deep-merge incoming body
    for section, values in body.items():
        if not isinstance(values, dict):
            continue
        if section not in overrides:
            overrides[section] = {}
        for key, val in values.items():
            if val is None:
                overrides[section].pop(key, None)
            else:
                overrides[section][key] = val
        # Clean up empty sections
        if not overrides[section]:
            del overrides[section]

    storage.write_json(_OVERRIDES_PATH, overrides)
    return _build_config_response(storage)


@router.get("/doc-types")
def get_doc_types() -> dict[str, Any]:
    """Return available document types grouped by source."""
    from src.utils.evaluation_config import EvaluationConfigLoader

    loader = EvaluationConfigLoader()

    return {
        "doc_types": loader.get_all_keys(),
        "groups": {
            "documents": {"label": "RAG Corpus", "types": loader.get_document_keys()},
        },
    }


@router.get("/concurrency")
def get_concurrency_limits(limiter: ConcurrencyLimiter = Depends(get_concurrency_limiter)) -> dict[str, int]:
    """Get current per-type concurrency limits."""
    return limiter.get_limits()


@router.put("/concurrency")
def update_concurrency_limits(
    overrides: dict[str, int],
    limiter: ConcurrencyLimiter = Depends(get_concurrency_limiter),
) -> dict[str, int]:
    """Update per-type concurrency limits."""
    return limiter.update_limits(overrides)
