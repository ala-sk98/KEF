"""Integration-style coverage for exporting Postgres corpus rows into local documents."""

from pathlib import Path

import pytest

from src.qa_generation import postgres_corpus
from src.qa_generation.postgres_corpus import (
    CorpusDocument,
    export_documents_to_directory,
    load_documents_from_postgres,
    quote_identifier_path,
)


class FakeConnection:
    def __init__(self):
        self.query = ""
        self.limit = None
        self.params = ()
        self.closed = False

    async def fetch(self, query, limit, *params):
        self.query = query
        self.limit = limit
        self.params = params
        return [
            {
                "source_url": "https://www.aircanada.com/refunds",
                "title": "Refund Policy",
                "text": " ".join(["Refund policy content for Air Canada customer support."] * 8),
                "chunk_count": 2,
            },
            {
                "source_url": "https://www.aircanada.com/credits",
                "title": "Travel Credits",
                "text": " ".join(["Travel credit content for Air Canada customer support."] * 8),
                "chunk_count": 3,
            },
        ]

    async def close(self):
        self.closed = True


def test_quote_identifier_path_rejects_unsafe_names():
    assert quote_identifier_path("public.embeddings", "table") == '"public"."embeddings"'
    with pytest.raises(ValueError):
        quote_identifier_path("embeddings; drop table embeddings", "table")


@pytest.mark.asyncio
async def test_export_postgres_corpus_materializes_generator_ready_documents(tmp_path, monkeypatch):
    conn = FakeConnection()

    async def fake_connect(dsn):
        assert dsn == "postgresql://example/corpus"
        return conn

    monkeypatch.setattr(postgres_corpus.asyncpg, "connect", fake_connect)

    documents = await load_documents_from_postgres(
        "postgresql://example/corpus",
        table="public.embeddings",
        max_documents=5,
    )
    manifest = export_documents_to_directory(documents, tmp_path)

    assert conn.closed
    assert conn.limit == 5
    assert conn.params[0] == "en"
    assert "%/ca/en/aco/home/%" in conn.params[1]
    assert "%/sitemap%" in conn.params[2]
    assert 'FROM "public"."embeddings"' in conn.query
    assert "selection_priority" in conn.query
    assert [document.source_url for document in documents] == [
        "https://www.aircanada.com/refunds",
        "https://www.aircanada.com/credits",
    ]
    assert len(manifest) == 2
    first_file = tmp_path / Path(manifest[0]["path"]).name
    text = first_file.read_text(encoding="utf-8")
    assert "Title: Refund Policy" in text
    assert "Source: https://www.aircanada.com/refunds" in text


@pytest.mark.asyncio
async def test_export_postgres_corpus_filters_can_be_disabled(tmp_path, monkeypatch):
    conn = FakeConnection()

    async def fake_connect(_dsn):
        return conn

    monkeypatch.setattr(postgres_corpus.asyncpg, "connect", fake_connect)

    await load_documents_from_postgres(
        "postgresql://example/corpus",
        source_url_include_patterns=None,
        source_url_exclude_patterns=None,
        language=None,
    )

    assert conn.params[0] is None
    assert conn.params[1] == []
    assert conn.params[2] == []


def test_export_document_filenames_are_stable(tmp_path):
    manifest = export_documents_to_directory(
        [
            CorpusDocument(
                source_url="https://www.aircanada.com/ca/en/aco/home/refunds.html",
                title="Refunds",
                text=" ".join(["Refund content"] * 20),
                chunk_count=1,
            )
        ],
        tmp_path,
    )

    assert manifest[0]["path"].endswith(".txt")
    assert (tmp_path / Path(manifest[0]["path"]).name).exists()
