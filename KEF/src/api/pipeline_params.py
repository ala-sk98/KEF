"""Shared pipeline parameter injection logic.

Used by both the pipeline retry endpoint and the PipelineMonitor to build
params for a pipeline step by merging original params with results from
previous steps.
"""

import logging
from typing import Any, Protocol

from src.job_platform.models import JobType, PipelineRun

logger = logging.getLogger(__name__)

# Maps completed job_type -> result key -> next step param key
PARAM_INJECTION: dict[str, dict[str, str]] = {
    JobType.QA_GENERATION: {
        "dataset_source": "dataset_source",
        "dataset_id": "dataset_id",
        "dataset_path": "qa_data_path",
    },
}


def _apply_pipeline_aliases(params: dict[str, Any], job_type: str) -> None:
    """Translate user-facing pipeline caps to the canonical per-job knobs.

    Pipeline callers naturally reach for ``max_docs`` / ``max_questions_per_doc``
    but generation reads ``max_files`` / ``questions_per_doc`` and evaluation
    reads ``max_questions``. Without this translation the
    user-facing keys are silently dropped (the request schema accepts
    arbitrary keys), and the evaluation step scans every Q&A file in the
    shared ``generated_qa/<doc_type>/`` directory — including accumulated
    files from earlier runs.

    The canonical key only fills in if the caller did not set it explicitly.
    Evaluation steps also default to retrieval-only scoring so generated QA
    probes do not incur judge calls unless the caller opted in.
    """
    max_docs = params.get("max_docs")
    qpd = params.get("max_questions_per_doc")

    if max_docs is not None:
        params.setdefault("max_files", max_docs)

    if job_type == JobType.QA_GENERATION:
        if qpd is not None:
            params.setdefault("questions_per_doc", qpd)
    elif job_type == JobType.EVALUATION:
        if qpd is not None and max_docs is not None:
            params.setdefault("max_questions", int(qpd) * int(max_docs))
        params.setdefault("enable_semantic_evaluation", False)
        params.setdefault("enable_llm_judge", False)
        params.setdefault("enable_retrieval_metrics", True)


class JobLookup(Protocol):
    """Protocol for fetching a job by ID (supports both job_manager and cache wrappers)."""

    def get_job(self, job_id: str) -> Any: ...


def inject_step_params(
    run: PipelineRun,
    step_idx: int,
    job_lookup: JobLookup,
) -> dict[str, Any]:
    """Build params for a pipeline step by injecting results from previous steps.

    Args:
        run: The pipeline run.
        step_idx: Index of the step to build params for.
        job_lookup: Object with a ``get_job(job_id)`` method.

    Returns:
        Merged parameter dict.
    """
    params: dict[str, Any] = dict(run.params)
    if step_idx > 0:
        prev_step = run.steps[step_idx - 1]
        if prev_step.job_id:
            try:
                prev_job = job_lookup.get_job(prev_step.job_id)
                injection_map = PARAM_INJECTION.get(prev_step.job_type, {})
                if prev_job.result:
                    for result_key, param_key in injection_map.items():
                        if result_key in prev_job.result:
                            params[param_key] = prev_job.result[result_key]
                            logger.info(
                                "Injected %s=%s from step %d (%s) result",
                                param_key,
                                prev_job.result[result_key],
                                step_idx - 1,
                                prev_step.job_type,
                            )
                        else:
                            logger.warning(
                                "Expected result key '%s' missing from step %d (%s) job %s — "
                                "step %d will use default for '%s'",
                                result_key,
                                step_idx - 1,
                                prev_step.job_type,
                                prev_step.job_id,
                                step_idx,
                                param_key,
                            )
                else:
                    logger.warning(
                        "Step %d (%s) job %s has no result — no parameters injected into step %d",
                        step_idx - 1,
                        prev_step.job_type,
                        prev_step.job_id,
                        step_idx,
                    )
            except FileNotFoundError:
                logger.warning(
                    "Could not find previous job %s for param injection",
                    prev_step.job_id,
                )
    _apply_pipeline_aliases(params, run.steps[step_idx].job_type)

    return params
