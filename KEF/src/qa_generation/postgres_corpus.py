"""PostgreSQL corpus export helpers for multi-document Q&A generation."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import asyncpg

from src.qa_evaluation_pipeline.datasets import slugify_dataset_id, source_id_from_url

_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?$")
DEFAULT_SOURCE_URL_INCLUDE_PATTERNS = ("%/ca/en/aco/home/%",)
DEFAULT_SOURCE_URL_EXCLUDE_PATTERNS = (
    "%?%",
    "%/about/media/%",
    "%/media/%",
    "%/mediafeed/%",
    "%/tagfeed/%",
    "%/sitemap%",
    "%signin%",
    "%sign-in%",
    "%login%",
)
DEFAULT_PRIORITY_SOURCE_PATTERNS = (
    "%/fly/customer-support/%",
    "%/plan/check-in-information%",
    "%/plan/baggage/%",
    "%/plan/accessibility%",
    "%/fly/onboard/%",
    "%/book/%",
)


@dataclass(frozen=True)
class CorpusDocument:
    source_url: str
    title: str
    text: str
    chunk_count: int


def quote_identifier_path(value: str, label: str) -> str:
    """Validate and quote a table or column identifier."""
    if not _IDENTIFIER_PATTERN.fullmatch(value):
        raise ValueError(f"{label} must be a simple SQL identifier or schema-qualified identifier")
    return ".".join(f'"{part}"' for part in value.split("."))


def _normalize_patterns(patterns: tuple[str, ...] | list[str] | None) -> list[str]:
    return [pattern.lower() for pattern in patterns or () if pattern]


def _document_filename(document: CorpusDocument, index: int) -> str:
    source_id = source_id_from_url(document.source_url, document.title)
    digest = hashlib.sha1(document.source_url.encode()).hexdigest()[:8]
    return f"{index:04d}_{slugify_dataset_id(source_id)}_{digest}.txt"


def _document_text(document: CorpusDocument) -> str:
    return (
        f"Title: {document.title}\n"
        f"Source: {document.source_url}\n"
        f"Chunks: {document.chunk_count}\n\n"
        f"{document.text.strip()}\n"
    )


async def load_documents_from_postgres(
    dsn: str,
    *,
    table: str = "embeddings",
    max_documents: int | None = None,
    min_words: int = 20,
    id_column: str = "embedding_id",
    text_column: str = "text",
    metadata_column: str = "metadata",
    title_column: str = "title",
    source_url_column: str = "sourceurl",
    language_column: str = "language",
    language: str | None = "en",
    source_url_include_patterns: tuple[str, ...] | list[str] | None = DEFAULT_SOURCE_URL_INCLUDE_PATTERNS,
    source_url_exclude_patterns: tuple[str, ...] | list[str] | None = DEFAULT_SOURCE_URL_EXCLUDE_PATTERNS,
) -> list[CorpusDocument]:
    """Load source-grouped corpus documents from the CHAIAgent embeddings table.

    Defaults intentionally select English Air Canada content pages and skip
    crawler noise such as root pages, login pages, sitemaps, media feeds, and
    query-string campaign URLs. The generator needs coherent policy-like pages,
    not an alphabetical dump of every indexed source.
    """
    quoted_table = quote_identifier_path(table, "table")
    quoted_id = quote_identifier_path(id_column, "id_column")
    quoted_text = quote_identifier_path(text_column, "text_column")
    quoted_metadata = quote_identifier_path(metadata_column, "metadata_column")
    quoted_title = quote_identifier_path(title_column, "title_column")
    quoted_source = quote_identifier_path(source_url_column, "source_url_column")
    quoted_language = quote_identifier_path(language_column, "language_column")
    include_patterns = _normalize_patterns(source_url_include_patterns)
    exclude_patterns = _normalize_patterns(source_url_exclude_patterns)
    priority_case = "\n".join(
        f"                WHEN source_url_lc LIKE '{pattern}' THEN {index}"
        for index, pattern in enumerate(DEFAULT_PRIORITY_SOURCE_PATTERNS)
    )

    query = f"""
        WITH chunks AS (
            SELECT
                COALESCE(
                    NULLIF({quoted_source}::text, ''),
                    NULLIF({quoted_metadata}->>'source_url', ''),
                    {quoted_id}::text
                ) AS source_url,
                COALESCE(
                    NULLIF({quoted_title}::text, ''),
                    NULLIF({quoted_metadata}->>'title', ''),
                    NULLIF({quoted_source}::text, ''),
                    {quoted_id}::text
                ) AS title,
                lower(
                    COALESCE(
                        NULLIF({quoted_language}::text, ''),
                        NULLIF({quoted_metadata}->>'language', ''),
                        ''
                    )
                ) AS language,
                {quoted_text}::text AS text,
                {quoted_id}::text AS chunk_id
            FROM {quoted_table}
            WHERE {quoted_text} IS NOT NULL AND length(trim({quoted_text}::text)) > 0
        ),
        filtered AS (
            SELECT
                *,
                lower(source_url) AS source_url_lc
            FROM chunks
            WHERE ($2::text IS NULL OR language = lower($2::text))
              AND (cardinality($3::text[]) = 0 OR lower(source_url) LIKE ANY($3::text[]))
              AND NOT (
                cardinality($4::text[]) > 0
                AND lower(source_url) LIKE ANY($4::text[])
              )
        )
        SELECT
            source_url,
            max(title) AS title,
            string_agg(text, E'\\n\\n' ORDER BY chunk_id) AS text,
            count(*)::int AS chunk_count,
            min(
                CASE
{priority_case}
                    ELSE 99
                END
            ) AS selection_priority
        FROM filtered
        GROUP BY source_url
        ORDER BY selection_priority, source_url
        LIMIT $1
    """

    conn = await asyncpg.connect(dsn)
    try:
        rows = await conn.fetch(query, max_documents, language, include_patterns, exclude_patterns)
    finally:
        await conn.close()

    documents: list[CorpusDocument] = []
    for row in rows:
        text = str(row["text"] or "").strip()
        if len(text.split()) < min_words:
            continue
        source_url = str(row["source_url"] or "").strip()
        title = str(row["title"] or source_url or "Untitled").strip()
        documents.append(
            CorpusDocument(
                source_url=source_url or title,
                title=title,
                text=text,
                chunk_count=int(row["chunk_count"] or 0),
            )
        )
    return documents


def export_documents_to_directory(documents: list[CorpusDocument], output_dir: str | Path) -> list[dict[str, Any]]:
    """Write corpus documents as text files with source metadata headers."""
    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)

    manifest: list[dict[str, Any]] = []
    for index, document in enumerate(documents, start=1):
        filename = _document_filename(document, index)
        path = target / filename
        path.write_text(_document_text(document), encoding="utf-8")
        manifest.append(
            {
                "path": str(path),
                "source_url": document.source_url,
                "title": document.title,
                "chunk_count": document.chunk_count,
                "word_count": len(document.text.split()),
            }
        )
    return manifest
