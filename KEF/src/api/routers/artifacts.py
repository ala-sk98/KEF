"""Artifact browsing endpoints for documents, QA pairs, and evaluations."""

import asyncio
import logging
import mimetypes
from pathlib import Path, PurePosixPath
from typing import Any

import asyncpg
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from src.api.dependencies import get_local_storage, get_storage
from src.api.exceptions import APIError
from src.job_platform.storage import LocalStorageBackend, StorageBackend
from src.qa_evaluation_pipeline.datasets import DATASET_SCHEMA_VERSION, DATASET_SOURCES, dataset_storage_path
from src.qa_evaluation_pipeline.document_metrics import calculate_document_level_metrics
from src.qa_evaluation_pipeline.source_diagnostics import (
    calculate_source_match_diagnostics,
    merge_source_diagnostics_into_document_metrics,
)
from src.qa_evaluation_pipeline.source_matching import normalize_source_id
from src.qa_generation.postgres_corpus import quote_identifier_path
from src.utils.config import secret_is_configured, settings
from src.utils.evaluation_config import EvaluationConfigLoader

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/artifacts", tags=["artifacts"])


def _filter_by_score_range(responses: list[dict[str, Any]], score_range: str) -> list[dict[str, Any]]:
    """Filter responses by a named score range."""

    def _score(r: dict[str, Any]) -> float | None:
        composite = r.get("evaluation_scores", {}).get("composite_score")
        if composite is None:
            composite = r.get("score")
        if isinstance(composite, int | float):
            return float(composite)
        return None

    ranges: dict[str, tuple[float | None, float | None]] = {
        "pass": (0.7, None),
        "fail": (None, 0.7),
        "excellent": (0.9, None),
        "good": (0.8, 0.9),
        "acceptable": (0.7, 0.8),
        "poor": (0.5, 0.7),
        "failing": (None, 0.5),
    }
    bounds = ranges.get(score_range)
    if bounds is None:
        return responses
    lo, hi = bounds
    # Items without a numeric composite score (e.g. infrastructure failures
    # that propagate as None) are excluded from every named range rather
    # than being silently bucketed as "failing".
    filtered: list[dict[str, Any]] = []
    for r in responses:
        s = _score(r)
        if s is None:
            continue
        if (lo is None or s >= lo) and (hi is None or s < hi):
            filtered.append(r)
    return filtered


def _validate_path_component(value: str, name: str = "path") -> None:
    """Reject path components containing '..' to prevent traversal attacks.

    Raises:
        APIError: If the value contains '..' or starts with '/'.
    """
    if ".." in value or value.startswith("/"):
        raise APIError(status_code=400, error="invalid_path", message=f"Invalid {name}: path traversal not allowed")


def _validate_dataset_source(value: str) -> None:
    """Reject unknown dataset sources before reading storage."""
    if value not in DATASET_SOURCES:
        allowed = ", ".join(sorted(DATASET_SOURCES))
        raise APIError(
            status_code=422,
            error="validation_error",
            message=f"dataset_source must be one of: {allowed}",
            details={"field": "dataset_source", "allowed": sorted(DATASET_SOURCES)},
        )


def _classify_doc_source(source_id: str, source_document_name: str = "") -> str:
    """Derive a document source category from stored Q&A metadata.

    Returns a slug for known Air Canada corpus sources where possible.
    """
    candidate = source_id or source_document_name
    if not candidate:
        return "other"

    # Match against known doc types from config
    known_types = {defn.doc_type for defn in EvaluationConfigLoader().get_all().values()}

    upper_id = candidate.upper()
    for doc_type in known_types:
        if upper_id.startswith(doc_type.upper()):
            return doc_type

    logger.debug("Could not classify doc source for source_id=%s, defaulting to 'other'", candidate)
    return "other"


def _get_qa_pairs_key(data: Any) -> str | None:
    """Return the key holding QA pairs in the data, or None if data is a list."""
    if isinstance(data, list):
        return None
    if "qa_pairs" in data:
        return "qa_pairs"
    return "pairs"


def _normalize_qa_pairs(data: Any) -> list:
    """Extract the QA pairs list from variable JSON structures."""
    key = _get_qa_pairs_key(data)
    if key is None:
        return list(data) if data is not None else []
    if key not in data:
        logger.warning("QA pairs key '%s' not found in data; returning empty list", key)
    return list(data.get(key, []))


def _dataset_summary(data: dict[str, Any], path: str) -> dict[str, Any]:
    """Build the list-endpoint summary for a normalized dataset artifact."""
    items = data.get("items", [])
    question_count = data.get("question_count", len(items) if isinstance(items, list) else 0)
    return {
        "dataset_source": data.get("dataset_source", ""),
        "dataset_id": data.get("dataset_id", Path(path).stem),
        "display_name": data.get("display_name", data.get("dataset_id", Path(path).stem)),
        "doc_type": data.get("doc_type", ""),
        "question_count": question_count,
        "created_at": data.get("created_at", ""),
        "path": path,
        "schema_version": data.get("schema_version", ""),
    }


def _dataset_response(data: dict[str, Any], path: str) -> dict[str, Any]:
    """Build the detail-endpoint response for a normalized dataset artifact."""
    rows = data.get("items", [])
    return {
        **_dataset_summary(data, path),
        "source_file": data.get("source_file", ""),
        "skipped_count": data.get("skipped_count", 0),
        "skipped_rows": data.get("skipped_rows", []),
        "rows": [{"index": i, **row} for i, row in enumerate(rows if isinstance(rows, list) else [])],
    }


def _raw_artifact_response(storage: StorageBackend, path: str, filename: str, not_found_message: str) -> Response:
    """Return a raw storage file with a browser-preview-friendly content type."""
    try:
        data = storage.read_file(path)
    except FileNotFoundError:
        raise APIError(status_code=404, error="not_found", message=not_found_message)
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    return Response(
        content=data,
        media_type=content_type,
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------


@router.get("/documents/types")
def list_document_types(storage: StorageBackend = Depends(get_storage)) -> dict[str, list[str]]:
    """List available document type directories."""
    return {"types": storage.list_dirs("documents")}


@router.get("/documents")
def list_documents(doc_type: str, storage: StorageBackend = Depends(get_storage)) -> dict[str, list[str]]:
    """List document files for a given doc_type."""
    _validate_path_component(doc_type, "doc_type")
    files = storage.list_files(f"documents/{doc_type}")
    return {"files": files}


@router.get("/documents/{doc_type}/{filename:path}")
def get_document_content(
    doc_type: str,
    filename: str,
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    """Return the raw content of a single document for in-browser preview."""
    _validate_path_component(doc_type, "doc_type")
    _validate_path_component(filename, "filename")
    path = f"documents/{doc_type}/{filename}"
    return _raw_artifact_response(storage, path, filename, f"Document not found: {filename}")


@router.get("/corpus-exports/types")
def list_corpus_export_types(storage: StorageBackend = Depends(get_storage)) -> dict[str, list[str]]:
    """List document types that have exported corpus snapshots."""
    return {"types": storage.list_dirs("corpus_exports")}


@router.get("/corpus-exports")
def list_corpus_exports(doc_type: str, storage: StorageBackend = Depends(get_storage)) -> dict[str, Any]:
    """List exported corpus snapshots for a document type."""
    _validate_path_component(doc_type, "doc_type")
    exports: list[dict[str, Any]] = []
    for export_id in storage.list_dirs(f"corpus_exports/{doc_type}"):
        path = f"corpus_exports/{doc_type}/{export_id}"
        exports.append(
            {
                "doc_type": doc_type,
                "export_id": export_id,
                "path": path,
                "file_count": len(storage.list_files(path)),
            }
        )
    return {"exports": exports}


@router.get("/corpus-exports/{doc_type}/{export_id}")
def list_corpus_export_files(
    doc_type: str,
    export_id: str,
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, list[str]]:
    """List files in a single exported corpus snapshot."""
    _validate_path_component(doc_type, "doc_type")
    _validate_path_component(export_id, "export_id")
    return {"files": storage.list_files(f"corpus_exports/{doc_type}/{export_id}")}


@router.get("/corpus-exports/{doc_type}/{export_id}/{filename:path}")
def get_corpus_export_content(
    doc_type: str,
    export_id: str,
    filename: str,
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    """Return a source-grouped exported corpus file for preview."""
    _validate_path_component(doc_type, "doc_type")
    _validate_path_component(export_id, "export_id")
    _validate_path_component(filename, "filename")
    path = f"corpus_exports/{doc_type}/{export_id}/{filename}"
    return _raw_artifact_response(storage, path, filename, f"Corpus export file not found: {filename}")


@router.delete("/documents/{doc_type}/{filename:path}")
def delete_document(
    doc_type: str,
    filename: str,
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, str]:
    """Delete a single document."""
    _validate_path_component(doc_type, "doc_type")
    _validate_path_component(filename, "filename")
    path = f"documents/{doc_type}/{filename}"
    if not storage.delete_file(path):
        raise APIError(status_code=404, error="not_found", message=f"Document not found: {filename}")
    return {"status": "deleted"}


@router.delete("/documents/{doc_type}")
def delete_document_type(
    doc_type: str,
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, str | int]:
    """Delete all documents for a doc_type."""
    _validate_path_component(doc_type, "doc_type")
    count = storage.delete_dir(f"documents/{doc_type}")
    return {"status": "deleted", "count": count}


@router.delete("/generated-qa/{file_id:path}")
def delete_qa_file(
    file_id: str,
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, str]:
    """Delete a single QA file."""
    _validate_path_component(file_id, "file_id")
    if not storage.delete_file(f"generated_qa/{file_id}"):
        raise APIError(status_code=404, error="not_found", message=f"QA file not found: {file_id}")
    return {"status": "deleted"}


# ---------------------------------------------------------------------------
# Evaluation Datasets
# ---------------------------------------------------------------------------


@router.get("/evaluation-datasets")
def list_evaluation_datasets(storage: StorageBackend = Depends(get_storage)) -> dict[str, Any]:
    """List normalized evaluation datasets."""
    datasets: list[dict[str, Any]] = []
    for dataset_source in storage.list_dirs("evaluation_sets"):
        if dataset_source not in DATASET_SOURCES:
            continue
        for path in storage.list_files(f"evaluation_sets/{dataset_source}", [".json"]):
            try:
                data = storage.read_json(path)
            except Exception:
                logger.warning("Failed to read evaluation dataset %s", path, exc_info=True)
                continue
            if isinstance(data, dict) and data.get("schema_version") == DATASET_SCHEMA_VERSION:
                datasets.append(_dataset_summary(data, path))
    datasets.sort(key=lambda item: (item.get("dataset_source", ""), item.get("dataset_id", "")))
    return {"datasets": datasets}


@router.get("/evaluation-datasets/{dataset_source}/{dataset_id}")
def get_evaluation_dataset(
    dataset_source: str,
    dataset_id: str,
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, Any]:
    """Get normalized evaluation dataset metadata and rows."""
    _validate_path_component(dataset_source, "dataset_source")
    _validate_path_component(dataset_id, "dataset_id")
    _validate_dataset_source(dataset_source)
    path = dataset_storage_path(dataset_source, dataset_id)
    try:
        data = storage.read_json(path)
    except FileNotFoundError:
        raise APIError(status_code=404, error="not_found", message=f"Evaluation dataset not found: {dataset_id}")
    if not isinstance(data, dict) or data.get("schema_version") != DATASET_SCHEMA_VERSION:
        raise APIError(status_code=422, error="invalid_dataset", message=f"Invalid evaluation dataset: {dataset_id}")
    return _dataset_response(data, path)


# ---------------------------------------------------------------------------
# QA Pairs
# ---------------------------------------------------------------------------


@router.get("/qa-pairs")
def list_qa_files(storage: StorageBackend = Depends(get_storage)) -> dict[str, Any]:
    """List QA pair JSON files with metadata.

    QA files are organized in subfolders by category (e.g., generated_qa/policy/,
    generated_qa/air_canada/). The subfolder name is the category.
    Files in the root generated_qa/ directory are classified using legacy heuristics.
    """
    # Collect files from category subfolders
    result = []
    subdirs = storage.list_dirs("generated_qa")
    for subdir in subdirs:
        if subdir == "skipped_documents":
            continue
        # Fast path: read a single manifest written by the QA job instead of
        # reading every individual file.
        manifest_path = f"generated_qa/{subdir}/_manifest.json"
        if storage.file_exists(manifest_path):
            try:
                manifest = storage.read_json(manifest_path)
                for item in manifest:
                    entry: dict[str, Any] = {
                        "name": f"{subdir}/{item['name']}",
                        "qa_count": item.get("qa_count", 0),
                        "average_quality": item.get("average_quality"),
                        "doc_source_category": subdir,
                    }
                    for k in ("is_deduplicated", "num_clusters", "deduplication_ratio", "total_original_questions"):
                        if k in item:
                            entry[k] = item[k]
                    result.append(entry)
                continue
            except Exception:
                pass  # fall through to per-file reads below
        subdir_files = storage.list_files(f"generated_qa/{subdir}", [".json"])
        for f in subdir_files:
            name = f.removeprefix("generated_qa/")
            if Path(name).name == "_manifest.json":
                continue
            try:
                data = storage.read_json(f)
                pairs = _normalize_qa_pairs(data)
                quality_metrics = data.get("quality_metrics", {}) if isinstance(data, dict) else {}
                entry = {
                    "name": name,
                    "qa_count": len(pairs),
                    "average_quality": quality_metrics.get("average_quality"),
                    "doc_source_category": subdir,
                }
                # Flag deduplicated question banks with extra metadata
                if isinstance(data, dict) and "deduplicated_at" in data:
                    entry["is_deduplicated"] = True
                    entry["num_clusters"] = data.get("num_clusters", 0)
                    entry["deduplication_ratio"] = data.get("deduplication_ratio")
                    entry["total_original_questions"] = data.get("total_original_questions")
                result.append(entry)
            except Exception:
                result.append({"name": name, "qa_count": 0, "average_quality": None, "doc_source_category": subdir})

    # Also collect files in root generated_qa/ (legacy flat structure)
    root_files = storage.list_files("generated_qa", [".json"])
    for f in root_files:
        name = f.removeprefix("generated_qa/")
        # Skip files that are in subfolders (already collected above) and manifest files.
        if "/" in name or name == "_manifest.json":
            continue
        try:
            data = storage.read_json(f)
            pairs = _normalize_qa_pairs(data)
            quality_metrics = data.get("quality_metrics", {}) if isinstance(data, dict) else {}
            source_id = data.get("document_id", "") if isinstance(data, dict) else ""
            source_doc = data.get("source_document_name", "") if isinstance(data, dict) else ""
            result.append(
                {
                    "name": name,
                    "qa_count": len(pairs),
                    "average_quality": quality_metrics.get("average_quality"),
                    "doc_source_category": _classify_doc_source(source_id, source_doc),
                }
            )
        except Exception:
            result.append({"name": name, "qa_count": 0, "average_quality": None, "doc_source_category": "other"})
    return {"files": result}


def _resolve_doc_type(storage: StorageBackend, filename: str | None) -> str | None:
    """Find which doc_type directory contains the given document filename."""
    if not filename:
        return None
    for doc_type_dir in storage.list_dirs("documents"):
        if storage.file_exists(f"documents/{doc_type_dir}/{filename}"):
            return doc_type_dir
    return None


@router.post("/qa-pairs/{doc_type}/rebuild-manifest", status_code=200)
def rebuild_qa_manifest(
    doc_type: str,
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, Any]:
    """Rebuild the _manifest.json for a doc_type QA prefix.

    Reads all QA files under generated_qa/{doc_type}/ and writes a summary
    manifest so the list endpoint doesn't need to fetch every file individually.
    Use this to backfill manifests for QA files uploaded before this feature.
    """
    _validate_path_component(doc_type, "doc_type")
    prefix = f"generated_qa/{doc_type}"
    files = storage.list_files(prefix, [".json"])
    manifest_entries = []
    errors = 0
    for f in files:
        if f.endswith("_manifest.json"):
            continue
        try:
            data = storage.read_json(f)
            pairs = data if isinstance(data, list) else data.get("qa_pairs", data.get("pairs", []))
            quality_metrics = data.get("quality_metrics", {}) if isinstance(data, dict) else {}
            entry: dict[str, Any] = {
                "name": f.split("/")[-1],
                "qa_count": len(pairs) if isinstance(pairs, list) else 0,
                "average_quality": quality_metrics.get("average_quality"),
            }
            if isinstance(data, dict) and "deduplicated_at" in data:
                entry["is_deduplicated"] = True
                entry["num_clusters"] = data.get("num_clusters", 0)
                entry["deduplication_ratio"] = data.get("deduplication_ratio")
                entry["total_original_questions"] = data.get("total_original_questions")
            manifest_entries.append(entry)
        except Exception:
            errors += 1

    import json as _json

    storage.write_file(f"{prefix}/_manifest.json", _json.dumps(manifest_entries, indent=2).encode())
    return {"doc_type": doc_type, "files_indexed": len(manifest_entries), "errors": errors}


@router.get("/qa-pairs/{file_id:path}")
def get_qa_file(file_id: str, storage: StorageBackend = Depends(get_storage)) -> dict[str, Any]:
    """Get QA file content with indexed pairs and metadata."""
    _validate_path_component(file_id, "file_id")
    data = storage.read_json(f"generated_qa/{file_id}")
    pairs = _normalize_qa_pairs(data)
    indexed = [{"index": i, **pair} for i, pair in enumerate(pairs)]
    quality_metrics = data.get("quality_metrics", {}) if isinstance(data, dict) else {}
    source_doc_name = data.get("source_document_name") if isinstance(data, dict) else None
    metadata: dict[str, Any] = {
        "qa_count": len(indexed),
        "average_quality": quality_metrics.get("average_quality"),
        "source_document_name": source_doc_name,
        "source_doc_type": _resolve_doc_type(storage, source_doc_name),
    }
    # Include cluster metadata for deduplicated banks
    if isinstance(data, dict) and "clusters" in data:
        metadata["clusters"] = data["clusters"]
        metadata["is_deduplicated"] = True
        metadata["num_clusters"] = data.get("num_clusters", 0)
    return {"pairs": indexed, "metadata": metadata}


def _save_qa_data(storage: StorageBackend, file_id: str, data: Any, pairs: list) -> None:
    """Write QA pairs back, preserving the original file structure."""
    key = _get_qa_pairs_key(data)
    if key is None:
        storage.write_json(f"generated_qa/{file_id}", pairs)
    else:
        data[key] = pairs
        storage.write_json(f"generated_qa/{file_id}", data)


def _validate_qa_pair(pair: dict[str, Any]) -> None:
    """Ensure a QA pair has the required question and answer fields."""
    missing = [f for f in ("question", "answer") if f not in pair]
    if missing:
        raise APIError(
            status_code=422,
            error="validation_error",
            message=f"QA pair missing required fields: {', '.join(missing)}",
            details={"missing_fields": missing},
        )


@router.post("/qa-pairs/{file_id:path}/pairs", status_code=201)
def add_qa_pair(
    file_id: str,
    pair: dict[str, Any],
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, str]:
    """Append a QA pair to a file."""
    _validate_path_component(file_id, "file_id")
    _validate_qa_pair(pair)
    data = storage.read_json(f"generated_qa/{file_id}")
    pairs = _normalize_qa_pairs(data)
    pairs.append(pair)
    _save_qa_data(storage, file_id, data, pairs)
    return {"status": "created"}


@router.put("/qa-pairs/{file_id:path}/pairs/{idx}")
def edit_qa_pair(
    file_id: str,
    idx: int,
    pair: dict[str, Any],
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, str]:
    """Update a QA pair at the specified index."""
    _validate_path_component(file_id, "file_id")
    _validate_qa_pair(pair)
    data = storage.read_json(f"generated_qa/{file_id}")
    pairs = _normalize_qa_pairs(data)
    if idx < 0 or idx >= len(pairs):
        raise APIError(status_code=404, error="not_found", message=f"Pair index {idx} out of range.")
    pairs[idx] = pair
    _save_qa_data(storage, file_id, data, pairs)
    return {"status": "updated"}


@router.delete("/qa-pairs/{file_id:path}/pairs/{idx}")
def delete_qa_pair(
    file_id: str,
    idx: int,
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, str]:
    """Delete a QA pair at the specified index."""
    _validate_path_component(file_id, "file_id")
    data = storage.read_json(f"generated_qa/{file_id}")
    pairs = _normalize_qa_pairs(data)
    if idx < 0 or idx >= len(pairs):
        raise APIError(status_code=404, error="not_found", message=f"Pair index {idx} out of range.")
    pairs.pop(idx)
    _save_qa_data(storage, file_id, data, pairs)
    return {"status": "deleted"}


# ---------------------------------------------------------------------------
# Evaluations
# ---------------------------------------------------------------------------


_EVAL_DIRS = ["evaluations", "rag_evaluations", "rag_qa_evaluations"]


def _iter_evaluation_metric_paths(storage: StorageBackend, prefix: str) -> list[str]:
    """Return all metrics.json paths below an evaluation directory."""
    paths: list[str] = []
    metrics_path = f"{prefix}/metrics.json"
    if storage.file_exists(metrics_path):
        paths.append(metrics_path)
    for child in storage.list_dirs(prefix):
        paths.extend(_iter_evaluation_metric_paths(storage, f"{prefix}/{child}"))
    return paths


def _evaluation_created_at(metrics: dict[str, Any]) -> str:
    metadata = metrics.get("metadata")
    if isinstance(metadata, dict) and metadata.get("timestamp"):
        return str(metadata["timestamp"])
    return str(metrics.get("generated_at", ""))


async def _fetch_corpus_source_ids_async() -> set[str] | None:
    if not secret_is_configured(settings.RAG_CORPUS_DATABASE_URL):
        return None
    table = quote_identifier_path(settings.RAG_CORPUS_TABLE, "table")
    dsn = settings.RAG_CORPUS_DATABASE_URL.get_secret_value().replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(dsn)
    try:
        rows = await conn.fetch(f"SELECT DISTINCT sourceurl::text AS source_url FROM {table} WHERE sourceurl IS NOT NULL")
    finally:
        await conn.close()
    return {source_id for row in rows if (source_id := normalize_source_id(row["source_url"]))}


def _fetch_corpus_source_ids() -> set[str] | None:
    try:
        return asyncio.run(_fetch_corpus_source_ids_async())
    except Exception:
        logger.debug("Could not load corpus source ids for source diagnostics", exc_info=True)
        return None


def _evaluation_responses_from_storage(storage: StorageBackend, run_id: str) -> list[dict[str, Any]]:
    responses_path = _resolve_eval_path(storage, run_id, "responses.json")
    responses_data = storage.read_json(responses_path)
    if isinstance(responses_data, list):
        responses = responses_data
    else:
        responses = responses_data.get("individual_results", responses_data.get("responses", []))
    return [r for r in responses if isinstance(r, dict) and r.get("status", "success") == "success"]


@router.get("/evaluations")
def list_evaluations(
    storage: StorageBackend = Depends(get_storage),
    local_storage: LocalStorageBackend = Depends(get_local_storage),
) -> dict[str, list[dict[str, Any]]]:
    """List evaluation runs by scanning evaluation output directories for metrics.json.

    Searches the local storage backend for metrics.json files.
    """
    runs = []
    seen: set[str] = set()

    # Keep the loop structure so the endpoint stays easy to extend if a second
    # storage source is introduced later.
    backends: list[StorageBackend] = [storage]
    if not isinstance(storage, LocalStorageBackend):
        backends.append(local_storage)

    for backend in backends:
        for eval_dir in _EVAL_DIRS:
            for metrics_path in _iter_evaluation_metric_paths(backend, eval_dir):
                run_id = PurePosixPath(metrics_path).parent.name
                if run_id in seen:
                    continue
                try:
                    mdata = backend.read_json(metrics_path)
                except FileNotFoundError:
                    continue
                except Exception:
                    logger.warning("Failed to read metrics for run %s", run_id, exc_info=True)
                    continue
                entry: dict[str, Any] = {
                    "run_id": run_id,
                    "metrics_path": metrics_path,
                    "doc_type": mdata.get("doc_type", ""),
                    "evaluation_mode": mdata.get("evaluation_mode", ""),
                    "created_at": _evaluation_created_at(mdata),
                }
                runs.append(entry)
                seen.add(run_id)
    return {"runs": runs}


def _resolve_eval_path(storage: StorageBackend, run_id: str, filename: str) -> str:
    """Find the evaluation file across known evaluation directories."""
    for eval_dir in _EVAL_DIRS:
        path = f"{eval_dir}/{run_id}/{filename}"
        if storage.file_exists(path):
            return path
    flat_path = f"{run_id}/{filename}"
    if storage.file_exists(flat_path):
        return flat_path
    for metrics_path in [path for eval_dir in _EVAL_DIRS for path in _iter_evaluation_metric_paths(storage, eval_dir)]:
        parent = PurePosixPath(metrics_path).parent
        if parent.name == run_id:
            path = f"{parent.as_posix()}/{filename}"
            if storage.file_exists(path):
                return path
    raise APIError(status_code=404, error="not_found", message=f"Evaluation not found: {run_id}")


@router.get("/evaluations/{run_id}/metrics")
def get_evaluation_metrics(
    run_id: str,
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, Any]:
    """Get metrics for a specific evaluation run."""
    _validate_path_component(run_id, "run_id")
    path = _resolve_eval_path(storage, run_id, "metrics.json")
    data: dict[str, Any] = storage.read_json(path)
    successful: list[dict[str, Any]] | None = None

    def _successful_responses() -> list[dict[str, Any]]:
        nonlocal successful
        if successful is None:
            successful = _evaluation_responses_from_storage(storage, run_id)
        return successful

    if not data.get("document_level_metrics", {}).get("documents"):
        try:
            successful = _successful_responses()
            data["document_level_metrics"] = calculate_document_level_metrics(successful)
        except Exception:
            logger.debug("Could not enrich document-level metrics for run %s", run_id, exc_info=True)
    if not data.get("source_match_diagnostics"):
        try:
            diagnostics = calculate_source_match_diagnostics(
                _successful_responses(),
                corpus_source_ids=_fetch_corpus_source_ids(),
                top_k=3,
            )
            data["source_match_diagnostics"] = diagnostics
        except Exception:
            logger.debug("Could not enrich source diagnostics for run %s", run_id, exc_info=True)
    try:
        merged_document_metrics = merge_source_diagnostics_into_document_metrics(
            data.get("document_level_metrics", {}),
            data.get("source_match_diagnostics"),
        )
        if merged_document_metrics:
            data["document_level_metrics"] = merged_document_metrics
    except Exception:
        logger.debug("Could not merge source diagnostics into document metrics for run %s", run_id, exc_info=True)
    return data


@router.get("/evaluations/{run_id}/responses")
def get_evaluation_responses(
    run_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    min_score: float | None = None,
    document_source: str | None = Query(default=None),
    category: str | None = Query(default=None),
    score_range: str | None = Query(default=None),
    storage: StorageBackend = Depends(get_storage),
) -> dict[str, Any]:
    """Get paginated evaluation responses with optional filtering."""
    _validate_path_component(run_id, "run_id")
    path = _resolve_eval_path(storage, run_id, "responses.json")
    data = storage.read_json(path)
    if isinstance(data, list):
        responses = data
    else:
        responses = data.get("individual_results", data.get("responses", []))

    # Collect unique filter values from the full (unfiltered) dataset
    unique_document_sources = sorted({r.get("document_id", "") for r in responses})
    unique_categories = sorted({r.get("category") or r.get("doc_type") or "uncategorized" for r in responses})

    # Apply filters
    if min_score is not None:

        def _numeric_score(r: dict[str, Any]) -> float | None:
            composite = r.get("evaluation_scores", {}).get("composite_score")
            if composite is None:
                composite = r.get("score")
            return float(composite) if isinstance(composite, int | float) else None

        responses = [r for r in responses if (s := _numeric_score(r)) is not None and s >= min_score]
    if document_source is not None:
        responses = [r for r in responses if r.get("document_id") == document_source]
    if category is not None:
        responses = [r for r in responses if (r.get("category") or r.get("doc_type") or "uncategorized") == category]
    if score_range is not None:
        responses = _filter_by_score_range(responses, score_range)

    total = len(responses)
    page = responses[offset : offset + limit]
    return {
        "responses": page,
        "total": total,
        "limit": limit,
        "offset": offset,
        "unique_document_sources": unique_document_sources,
        "unique_categories": unique_categories,
    }
