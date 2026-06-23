"""Integration-style coverage for Postgres-backed Q&A generation jobs."""

from pathlib import Path

import pytest
from pydantic import SecretStr

import qa_generation.openai_multi_doc_generator as generator_module
import qa_generation.postgres_corpus as corpus_module
import utils.config as runtime_config
from src.job_platform.job_runner import JobRunner
from src.job_platform.models import JobType
from src.job_platform.storage import LocalStorageBackend
from src.qa_generation.postgres_corpus import CorpusDocument
from src.utils.config import settings


class FakeGenerator:
    documents_path = ""

    def __init__(self, **kwargs):
        self.kwargs = kwargs

    async def generate(self, *, documents_path, max_files, progress_callback):
        FakeGenerator.documents_path = documents_path
        files = sorted(Path(documents_path).glob("*.txt"))
        assert len(files) == 2
        assert "Source: https://www.aircanada.com/refunds" in files[0].read_text(encoding="utf-8")
        return {
            "status": "completed",
            "dataset_source": "agent_generated",
            "dataset_id": "postgres_multi_doc_probe",
            "dataset_path": "evaluation_sets/agent_generated/postgres_multi_doc_probe.json",
            "question_count": 1,
            "statistics": {
                "total_documents": len(files),
                "total_groups": 1,
                "successful_groups": 1,
                "failed_groups": 0,
                "rejected_questions": 0,
            },
        }


@pytest.mark.asyncio
async def test_qa_generation_job_exports_configured_postgres_corpus(tmp_path, monkeypatch):
    async def fake_load_documents(dsn, *, table, max_documents=None, min_words=20, **_kwargs):
        assert dsn == "postgresql://corpus.example/aircanada"
        assert table == "embeddings"
        assert max_documents == 2
        assert min_words == 20
        return [
            CorpusDocument(
                source_url="https://www.aircanada.com/refunds",
                title="Refund Policy",
                text=" ".join(["Refund content for Air Canada policy."] * 8),
                chunk_count=2,
            ),
            CorpusDocument(
                source_url="https://www.aircanada.com/credits",
                title="Travel Credits",
                text=" ".join(["Credit content for Air Canada policy."] * 8),
                chunk_count=3,
            ),
        ]

    monkeypatch.setattr(settings, "OPENAI_API_KEY", SecretStr("test-key"))
    monkeypatch.setattr(settings, "OPENAI_MODEL", "gpt-5.5")
    monkeypatch.setattr(settings, "RAG_CORPUS_DATABASE_URL", SecretStr("postgresql://corpus.example/aircanada"))
    monkeypatch.setattr(settings, "RAG_CORPUS_TABLE", "embeddings")
    monkeypatch.setattr(runtime_config.settings, "OPENAI_API_KEY", SecretStr("test-key"))
    monkeypatch.setattr(runtime_config.settings, "OPENAI_MODEL", "gpt-5.5")
    monkeypatch.setattr(
        runtime_config.settings,
        "RAG_CORPUS_DATABASE_URL",
        SecretStr("postgresql://corpus.example/aircanada"),
    )
    monkeypatch.setattr(runtime_config.settings, "RAG_CORPUS_TABLE", "embeddings")
    monkeypatch.setattr(generator_module, "OpenAIMultiDocumentQAGenerator", FakeGenerator)
    monkeypatch.setattr(corpus_module, "load_documents_from_postgres", fake_load_documents)

    runner = JobRunner(
        "postgres-qa-job",
        JobType.QA_GENERATION.value,
        {
            "doc_type": "air_canada",
            "corpus_source": "postgres",
            "max_files": 2,
            "dataset_id": "postgres_multi_doc_probe",
        },
        LocalStorageBackend(tmp_path / "storage"),
        db_pool=None,
    )

    result = await runner._run_qa_generation()

    assert result["dataset_id"] == "postgres_multi_doc_probe"
    assert result["corpus_export"] == {
        "source": "postgres",
        "table": "embeddings",
        "documents_path": "data/corpus_exports/air_canada/postgres-qa-job",
        "document_count": 2,
    }
    assert FakeGenerator.documents_path == "data/corpus_exports/air_canada/postgres-qa-job"
