"""Tests for the remaining generate-and-evaluate pipeline preset."""

from unittest.mock import MagicMock

from src.api.pipeline_params import inject_step_params
from src.api.pipeline_presets import PRESETS, REQUIRED_PARAMS, validate_params
from src.job_platform.models import JobStatus, JobType, PipelinePreset, PipelineRun, PipelineStep


def _run_with_caps(caps: dict) -> PipelineRun:
    return PipelineRun(
        pipeline_run_id="cap-run",
        preset=PipelinePreset.GENERATE_AND_EVALUATE,
        params={"doc_type": "air_canada", **caps},
        steps=[
            PipelineStep(step=0, job_type=JobType.QA_GENERATION, status=JobStatus.PENDING),
            PipelineStep(step=1, job_type=JobType.EVALUATION, status=JobStatus.PENDING),
        ],
    )


def test_generate_and_evaluate_preset_steps():
    assert PRESETS[PipelinePreset.GENERATE_AND_EVALUATE] == [JobType.QA_GENERATION, JobType.EVALUATION]


def test_generate_and_evaluate_requires_doc_type():
    assert REQUIRED_PARAMS[PipelinePreset.GENERATE_AND_EVALUATE] == ["doc_type"]
    validate_params(PipelinePreset.GENERATE_AND_EVALUATE, {"doc_type": "air_canada"})


def test_generation_step_maps_questions_per_doc():
    run = _run_with_caps({"max_docs": 3, "max_questions_per_doc": 1})
    params = inject_step_params(run, 0, MagicMock())
    assert params["max_files"] == 3
    assert params["questions_per_doc"] == 1


def test_evaluation_step_caps_max_questions():
    run = _run_with_caps({"max_docs": 3, "max_questions_per_doc": 2})
    params = inject_step_params(run, 1, MagicMock())
    assert params["max_files"] == 3
    assert params["max_questions"] == 6


def test_evaluation_step_uses_generated_dataset_params():
    run = _run_with_caps({})
    run.steps[0].job_id = "qa-job"
    job_lookup = MagicMock()
    job_lookup.get_job.return_value.result = {
        "dataset_source": "agent_generated",
        "dataset_id": "multi_doc_probe",
        "dataset_path": "evaluation_sets/agent_generated/multi_doc_probe.json",
    }

    params = inject_step_params(run, 1, job_lookup)

    assert params["dataset_source"] == "agent_generated"
    assert params["dataset_id"] == "multi_doc_probe"
    assert params["qa_data_path"] == "evaluation_sets/agent_generated/multi_doc_probe.json"


def test_explicit_canonical_keys_take_precedence():
    run = _run_with_caps(
        {"max_docs": 3, "max_questions_per_doc": 2, "max_files": 99, "max_questions": 999}
    )
    params = inject_step_params(run, 1, MagicMock())
    assert params["max_files"] == 99
    assert params["max_questions"] == 999


def test_eval_step_skips_max_questions_when_max_docs_missing():
    run = _run_with_caps({"max_questions_per_doc": 2})
    params = inject_step_params(run, 1, MagicMock())
    assert "max_questions" not in params
