"""Normalized evaluation dataset import and loading helpers."""

from __future__ import annotations

import csv
import hashlib
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

DATASET_SCHEMA_VERSION = "evaluation_dataset/v1"
DATASET_SOURCES = {"manual_curated", "agent_generated", "mixed"}

_QUESTION_PATTERN = re.compile(r"<question>\s*(.*?)\s*</question>", re.IGNORECASE | re.DOTALL)
_URL_PATTERN = re.compile(r"https?://[^\s,]+")
_SAFE_ID_PATTERN = re.compile(r"[^a-zA-Z0-9_-]+")


def slugify_dataset_id(value: str) -> str:
    """Return a filesystem-safe dataset identifier."""
    slug = _SAFE_ID_PATTERN.sub("_", value.strip()).strip("_").lower()
    if not slug:
        raise ValueError("dataset_id cannot be empty")
    return slug


def validate_dataset_source(value: str) -> str:
    """Validate and normalize a dataset source."""
    normalized = value.strip().lower()
    if normalized not in DATASET_SOURCES:
        allowed = ", ".join(sorted(DATASET_SOURCES))
        raise ValueError(f"dataset_source must be one of: {allowed}")
    return normalized


def extract_question(user_intention: str) -> str:
    """Extract the intended user question from a product-team CSV row."""
    match = _QUESTION_PATTERN.search(user_intention or "")
    return match.group(1).strip() if match else ""


def extract_source_url(scenario_name: str) -> str | None:
    """Extract the first URL embedded in a scenario name, if present."""
    match = _URL_PATTERN.search(scenario_name or "")
    if not match:
        return None
    return match.group(0).rstrip(").]")


def source_id_from_url(url: str | None, fallback: str) -> str:
    """Create a compact source/document id from a URL or fallback string."""
    if url:
        parsed = urlparse(url)
        candidate = Path(parsed.path).stem or parsed.netloc
    else:
        candidate = fallback
    source_id = _SAFE_ID_PATTERN.sub("_", candidate.strip()).strip("_").lower()
    return source_id or "unknown_source"


def _stable_question_id(dataset_id: str, source_row_number: int, scenario_name: str, question: str) -> str:
    raw = f"{dataset_id}|{source_row_number}|{scenario_name}|{question}".encode()
    digest = hashlib.sha1(raw).hexdigest()[:10]
    return f"{dataset_id}_r{source_row_number:06d}_{digest}"


def _display_name(dataset_id: str) -> str:
    return dataset_id.replace("_", " ").replace("-", " ").title()


def _metadata_from_row(row: dict[str, str], source_row_number: int, source_file: str) -> dict[str, Any]:
    judge_scores: dict[str, str] = {}
    judge_rationales: dict[str, str] = {}
    for key, value in row.items():
        if not key.startswith("FAQ Judge:"):
            continue
        if key.endswith(" - rationale"):
            judge_rationales[key.removesuffix(" - rationale")] = value
        else:
            judge_scores[key] = value

    return {
        "scenario_name": row.get("scenario_name", ""),
        "source_row_number": source_row_number,
        "source_file": source_file,
        "persona": row.get("persona", ""),
        "simulation_model": row.get("simulation_model", ""),
        "verbosity": row.get("verbosity", ""),
        "session_id": row.get("session_id", ""),
        "diversity_seed_phrase": row.get("diversity_seed_phrase", ""),
        "is_chat_seed_diverged": row.get("is_chat_seed_diverged", ""),
        "judge_scores": judge_scores,
        "judge_rationales": judge_rationales,
    }


def import_product_team_csv(
    source: str | Path,
    *,
    dataset_source: str,
    dataset_id: str,
    doc_type: str,
    display_name: str | None = None,
) -> dict[str, Any]:
    """Convert a product-team CSV export into the normalized dataset format."""
    source_path = Path(source)
    normalized_source = validate_dataset_source(dataset_source)
    normalized_dataset_id = slugify_dataset_id(dataset_id)
    rows: list[dict[str, Any]] = []
    skipped_rows: list[dict[str, Any]] = []

    with source_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for index, row in enumerate(reader, start=2):
            scenario_name = row.get("scenario_name", "")
            question = extract_question(row.get("user_intention", ""))
            answer = (row.get("expected_outcome") or "").strip()
            if not question or not answer:
                skipped_rows.append(
                    {
                        "source_row_number": index,
                        "scenario_name": scenario_name,
                        "reason": "missing_question" if not question else "missing_expected_outcome",
                    }
                )
                continue

            source_url = extract_source_url(scenario_name)
            document_id = source_id_from_url(source_url, scenario_name)
            rows.append(
                {
                    "question_id": _stable_question_id(normalized_dataset_id, index, scenario_name, question),
                    "document_id": document_id,
                    "question": question,
                    "answer": answer,
                    "expected_sources": [source_url] if source_url else [],
                    "question_number": len(rows) + 1,
                    "document_type": doc_type,
                    "provenance": {
                        "dataset_source": normalized_source,
                        "dataset_id": normalized_dataset_id,
                        "source_row_number": index,
                        "source_file": str(source_path),
                    },
                    "metadata": _metadata_from_row(row, index, str(source_path)),
                }
            )

    return {
        "schema_version": DATASET_SCHEMA_VERSION,
        "dataset_id": normalized_dataset_id,
        "dataset_source": normalized_source,
        "display_name": display_name or _display_name(normalized_dataset_id),
        "doc_type": doc_type,
        "created_at": datetime.now(UTC).isoformat(),
        "source_file": str(source_path),
        "question_count": len(rows),
        "skipped_count": len(skipped_rows),
        "skipped_rows": skipped_rows,
        "items": rows,
    }


def dataset_storage_path(dataset_source: str, dataset_id: str) -> str:
    """Return the storage-relative path for a normalized dataset."""
    source = validate_dataset_source(dataset_source)
    safe_id = slugify_dataset_id(dataset_id.removesuffix(".json"))
    return f"evaluation_sets/{source}/{safe_id}.json"


def dataset_to_qa_items(data: dict[str, Any], file_path: str, doc_type: str = "") -> list[dict[str, Any]]:
    """Convert a normalized dataset artifact into QADataLoader-compatible items."""
    if data.get("schema_version") != DATASET_SCHEMA_VERSION:
        return []

    effective_doc_type = doc_type or data.get("doc_type", "air_canada")
    dataset_source = data.get("dataset_source", "")
    dataset_id = data.get("dataset_id", "")
    items: list[dict[str, Any]] = []

    for index, row in enumerate(data.get("items", []), start=1):
        if not isinstance(row, dict):
            continue
        question = str(row.get("question", "")).strip()
        answer = str(row.get("answer", "")).strip()
        question_id = str(row.get("question_id", "")).strip()
        document_id = str(row.get("document_id") or f"{dataset_id}_row_{index}").strip()
        if not question or not answer or not question_id or not document_id:
            continue

        items.append(
            {
                "question_id": question_id,
                "document_id": document_id,
                "question": question,
                "answer": answer,
                "source_file": file_path,
                "question_number": row.get("question_number", index),
                "metadata": row.get("metadata", {}),
                "document_type": effective_doc_type,
                "expected_sources": row.get("expected_sources", []),
                "dataset_source": dataset_source,
                "dataset_id": dataset_id,
                "provenance": row.get(
                    "provenance",
                    {"dataset_source": dataset_source, "dataset_id": dataset_id},
                ),
            }
        )

    return items
