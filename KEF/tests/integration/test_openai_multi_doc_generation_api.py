"""Integration-style coverage for generated multi-document datasets."""

import json
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from src.api.app import create_app
from src.api.dependencies import get_job_manager, get_storage
from src.api.pipeline_params import inject_step_params
from src.job_platform.models import JobStatus, JobType, PipelinePreset, PipelineRun, PipelineStep
from src.job_platform.storage import LocalStorageBackend
from src.qa_generation.openai_multi_doc_generator import OpenAIMultiDocumentQAGenerator
from src.utils.config import settings


class FakeGenerator(OpenAIMultiDocumentQAGenerator):
    async def _post_response(self, payload):
        return {
            "output_text": json.dumps(
                {
                    "items": [
                        {
                            "question": "How should an agent explain refunds and credits together?",
                            "answer": "The refund source explains where money returns, and the credit source explains when credits can apply.",
                            "required_sources": ["refund_policy", "refund_credit"],
                            "evidence": [
                                {"source_url": "refund_policy", "span": "Refunds return to the original card."},
                                {"source_url": "refund_credit", "span": "Credits apply only when fare rules permit."},
                            ],
                            "single_source_answerable": False,
                            "difficulty": "multi_doc",
                            "why_each_source_is_necessary": {
                                "refund_policy": "Needed for refund destination.",
                                "refund_credit": "Needed for credit eligibility.",
                            },
                        }
                    ]
                }
            )
        }


def _write_doc(path, text: str) -> None:
    path.write_text(
        f"Air Canada customer support page with enough words for generation. {text} "
        "More policy context follows with additional customer guidance details.",
        encoding="utf-8",
    )


@pytest.fixture
def storage(tmp_path):
    return LocalStorageBackend(tmp_path / "storage")


@pytest.mark.asyncio
async def test_generated_dataset_is_visible_through_artifacts_api(tmp_path, storage, monkeypatch):
    monkeypatch.setattr(settings, "OPENAI_API_KEY", SecretStr("test-key"))
    monkeypatch.setattr(settings, "OPENAI_MODEL", "gpt-5.5")

    docs = tmp_path / "docs"
    docs.mkdir()
    _write_doc(docs / "refund_policy.txt", "Refunds return to the original card.")
    _write_doc(docs / "refund_credit.txt", "Credits apply only when fare rules permit.")

    generator = FakeGenerator(
        storage=storage,
        doc_type="air_canada",
        questions_per_group=1,
        dataset_id="api_visible_multi_doc",
        max_groups=1,
    )
    generation_result = await generator.generate(documents_path=str(docs))

    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: MagicMock()
    with TestClient(app) as client:
        list_resp = client.get("/api/v1/artifacts/evaluation-datasets")
        detail_resp = client.get("/api/v1/artifacts/evaluation-datasets/agent_generated/api_visible_multi_doc")

    assert list_resp.status_code == 200
    assert list_resp.json()["datasets"][0]["dataset_source"] == "agent_generated"
    assert detail_resp.status_code == 200
    assert detail_resp.json()["rows"][0]["expected_sources"] == ["refund_policy", "refund_credit"]

    pipeline = PipelineRun(
        pipeline_run_id="generated-dataset-handoff",
        preset=PipelinePreset.GENERATE_AND_EVALUATE,
        params={"doc_type": "air_canada"},
        steps=[
            PipelineStep(
                step=0,
                job_type=JobType.QA_GENERATION,
                job_id="qa-generation-job",
                status=JobStatus.COMPLETED,
            ),
            PipelineStep(step=1, job_type=JobType.EVALUATION, status=JobStatus.PENDING),
        ],
    )
    job_lookup = MagicMock()
    job_lookup.get_job.return_value.result = generation_result

    evaluation_params = inject_step_params(pipeline, 1, job_lookup)

    assert evaluation_params["dataset_source"] == "agent_generated"
    assert evaluation_params["dataset_id"] == "api_visible_multi_doc"
    assert evaluation_params["qa_data_path"] == "evaluation_sets/agent_generated/api_visible_multi_doc.json"
    assert evaluation_params["enable_semantic_evaluation"] is False
    assert evaluation_params["enable_llm_judge"] is False
    assert evaluation_params["enable_retrieval_metrics"] is True


def test_pipeline_handoff_preserves_explicit_judge_overrides():
    pipeline = PipelineRun(
        pipeline_run_id="generated-dataset-handoff",
        preset=PipelinePreset.GENERATE_AND_EVALUATE,
        params={"doc_type": "air_canada", "enable_llm_judge": True, "enable_semantic_evaluation": True},
        steps=[
            PipelineStep(
                step=0,
                job_type=JobType.QA_GENERATION,
                job_id="qa-generation-job",
                status=JobStatus.COMPLETED,
            ),
            PipelineStep(step=1, job_type=JobType.EVALUATION, status=JobStatus.PENDING),
        ],
    )
    job_lookup = MagicMock()
    job_lookup.get_job.return_value.result = {
        "dataset_source": "agent_generated",
        "dataset_id": "api_visible_multi_doc",
        "dataset_path": "evaluation_sets/agent_generated/api_visible_multi_doc.json",
    }

    evaluation_params = inject_step_params(pipeline, 1, job_lookup)

    assert evaluation_params["enable_llm_judge"] is True
    assert evaluation_params["enable_semantic_evaluation"] is True
    assert evaluation_params["enable_retrieval_metrics"] is True
