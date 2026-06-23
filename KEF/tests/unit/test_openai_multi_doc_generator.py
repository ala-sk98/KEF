"""Tests for OpenAI multi-document Q&A generation."""

import json

import pytest
from pydantic import SecretStr

from src.qa_generation.openai_multi_doc_generator import OpenAIMultiDocumentQAGenerator
from src.utils.config import settings


class FakeOpenAIGenerator(OpenAIMultiDocumentQAGenerator):
    async def _post_response(self, payload):
        self.payload = payload
        return {
            "output_text": json.dumps(
                {
                    "items": [
                        {
                            "question": "How do refund timing and credit options interact?",
                            "answer": "Refund timing follows the refund policy, while credit options depend on the payment policy.",
                            "required_sources": ["refund_policy", "refund_credit"],
                            "evidence": [
                                {
                                    "source_url": "refund_policy",
                                    "span": "Refunds are returned to the original form of payment.",
                                },
                                {
                                    "source_url": "refund_credit",
                                    "span": "Travel credits can apply when the fare rules allow credit.",
                                },
                            ],
                            "single_source_answerable": False,
                            "difficulty": "multi_doc",
                            "why_each_source_is_necessary": {
                                "refund_policy": "Provides the refund destination.",
                                "refund_credit": "Provides the travel-credit condition.",
                            },
                        }
                    ]
                }
            )
        }


class FlakyOpenAIGenerator(FakeOpenAIGenerator):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.calls = 0

    async def _post_response(self, payload):
        self.calls += 1
        if self.calls == 1:
            return {"status": "completed", "output": [{"type": "reasoning"}]}
        return await super()._post_response(payload)


@pytest.fixture
def openai_settings(monkeypatch):
    monkeypatch.setattr(settings, "OPENAI_API_KEY", SecretStr("test-key"))
    monkeypatch.setattr(settings, "OPENAI_MODEL", "gpt-5.5")
    monkeypatch.setattr(settings, "OPENAI_REASONING_EFFORT", "xhigh")


def _write_doc(path, body: str) -> None:
    path.write_text(
        "Air Canada customer support information. " + body + " This policy detail is used for evaluation testing.",
        encoding="utf-8",
    )


@pytest.mark.asyncio
async def test_generator_writes_agent_generated_dataset(tmp_path, storage, openai_settings):
    docs = tmp_path / "docs"
    docs.mkdir()
    _write_doc(docs / "refund_policy.txt", "Refunds are returned to the original form of payment.")
    _write_doc(docs / "refund_credit.txt", "Travel credits can apply when the fare rules allow credit.")

    generator = FakeOpenAIGenerator(
        storage=storage,
        doc_type="air_canada",
        questions_per_group=1,
        dataset_id="multi_doc_probe",
        max_groups=1,
    )

    result = await generator.generate(documents_path=str(docs))

    assert result["dataset_source"] == "agent_generated"
    assert result["dataset_id"] == "multi_doc_probe"
    assert result["question_count"] == 1
    artifact = storage.read_json("evaluation_sets/agent_generated/multi_doc_probe.json")
    assert artifact["schema_version"] == "evaluation_dataset/v1"
    assert artifact["items"][0]["expected_sources"] == ["refund_policy", "refund_credit"]
    assert artifact["items"][0]["provenance"]["dataset_source"] == "agent_generated"
    assert artifact["items"][0]["metadata"]["question_type"] == "multi_document"
    assert artifact["items"][0]["metadata"]["single_source_answerable"] is False
    assert artifact["items"][0]["metadata"]["difficulty"] == "multi_doc"
    assert generator.payload["model"] == "gpt-5.5"
    assert generator.payload["reasoning"]["effort"] == "xhigh"


@pytest.mark.asyncio
async def test_generator_retries_unparseable_openai_response(tmp_path, storage, openai_settings):
    docs = tmp_path / "docs"
    docs.mkdir()
    _write_doc(docs / "refund_policy.txt", "Refunds are returned to the original form of payment.")
    _write_doc(docs / "refund_credit.txt", "Travel credits can apply when the fare rules allow credit.")

    generator = FlakyOpenAIGenerator(
        storage=storage,
        doc_type="air_canada",
        questions_per_group=1,
        dataset_id="multi_doc_probe",
        max_groups=1,
    )

    result = await generator.generate(documents_path=str(docs))

    assert generator.calls == 2
    assert result["question_count"] == 1


def test_loader_uses_exported_source_headers(tmp_path, storage, openai_settings):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "refunds.txt").write_text(
        "Title: Refund Policy\n"
        "Source: https://www.aircanada.com/refunds\n\n"
        "Air Canada customer support information with enough policy words for evaluation testing. "
        "Refunds are returned to the original form of payment when fare rules allow processing.",
        encoding="utf-8",
    )
    (docs / "credits.txt").write_text(
        "Title: Travel Credits\n"
        "Source: https://www.aircanada.com/credits\n\n"
        "Air Canada customer support information with enough policy words for evaluation testing. "
        "Travel credits can apply when the fare rules allow future travel credit.",
        encoding="utf-8",
    )
    generator = FakeOpenAIGenerator(storage=storage, dataset_id="multi_doc_probe")

    loaded = generator._load_documents(docs)

    assert {document.title for document in loaded} == {"Refund Policy", "Travel Credits"}
    assert {document.source_url for document in loaded} == {
        "https://www.aircanada.com/refunds",
        "https://www.aircanada.com/credits",
    }


@pytest.mark.asyncio
async def test_generator_rejects_single_source_questions(tmp_path, storage, openai_settings):
    docs = tmp_path / "docs"
    docs.mkdir()
    _write_doc(docs / "refund_policy.txt", "Refunds are returned to the original form of payment.")
    _write_doc(docs / "refund_credit.txt", "Travel credits can apply when the fare rules allow credit.")
    generator = FakeOpenAIGenerator(storage=storage, dataset_id="multi_doc_probe")
    group = generator._load_documents(docs)[:2]

    valid, rejected = generator._verify_group_items(
        [
            {
                "question": "Where do refunds go?",
                "answer": "Refunds go to the original form of payment.",
                "required_sources": ["refund_policy"],
                "evidence": [
                    {"source_url": "refund_policy", "span": "Refunds are returned to the original form of payment."}
                ],
                "single_source_answerable": True,
                "why_each_source_is_necessary": {"refund_policy": "Provides the refund destination."},
            }
        ],
        group,
    )

    assert valid == []
    assert rejected == 1


def test_generator_rejects_missing_single_source_verdict(tmp_path, storage, openai_settings):
    docs = tmp_path / "docs"
    docs.mkdir()
    _write_doc(docs / "refund_policy.txt", "Refunds are returned to the original form of payment.")
    _write_doc(docs / "refund_credit.txt", "Travel credits can apply when the fare rules allow credit.")
    generator = FakeOpenAIGenerator(storage=storage, dataset_id="multi_doc_probe")
    group = generator._load_documents(docs)[:2]

    valid, rejected = generator._verify_group_items(
        [
            {
                "question": "How do refunds and credits interact?",
                "answer": "Refunds return to the original payment method; credits depend on fare rules.",
                "required_sources": ["refund_policy", "refund_credit"],
                "evidence": [
                    {"source_url": "refund_policy", "span": "Refunds are returned to the original form of payment."},
                    {"source_url": "refund_credit", "span": "Travel credits can apply when the fare rules allow credit."},
                ],
                "why_each_source_is_necessary": {
                    "refund_policy": "Provides the refund destination.",
                    "refund_credit": "Provides the credit condition.",
                },
            }
        ],
        group,
    )

    assert valid == []
    assert rejected == 1


def test_generator_rejects_required_source_without_supported_evidence(tmp_path, storage, openai_settings):
    docs = tmp_path / "docs"
    docs.mkdir()
    _write_doc(docs / "refund_policy.txt", "Refunds are returned to the original form of payment.")
    _write_doc(docs / "refund_credit.txt", "Travel credits can apply when the fare rules allow credit.")
    _write_doc(docs / "refund_rules.txt", "Refund rules vary based on the ticket type.")
    generator = FakeOpenAIGenerator(storage=storage, dataset_id="multi_doc_probe")
    group = generator._load_documents(docs)[:3]

    valid, rejected = generator._verify_group_items(
        [
            {
                "question": "How do refunds, credits, and fare rules interact?",
                "answer": "Refunds return to original payment, credits depend on fare rules, and ticket type matters.",
                "required_sources": ["refund_policy", "refund_credit", "refund_rules"],
                "evidence": [
                    {"source_url": "refund_policy", "span": "Refunds are returned to the original form of payment."},
                    {"source_url": "refund_credit", "span": "Travel credits can apply when the fare rules allow credit."},
                ],
                "single_source_answerable": False,
                "why_each_source_is_necessary": {
                    "refund_policy": "Provides the refund destination.",
                    "refund_credit": "Provides the credit condition.",
                    "refund_rules": "Provides the ticket-type limitation.",
                },
            }
        ],
        group,
    )

    assert valid == []
    assert rejected == 1
