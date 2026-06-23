import argparse
from datetime import UTC, datetime
from pathlib import Path

import pytest

from scripts.evaluation.run_curated_baseline import (
    apply_evaluation_env,
    build_parser,
    make_run_id,
    resolve_dataset_path,
    resolve_question_limit,
    summarize_results,
)


def test_resolve_question_limit_uses_preset_and_override():
    assert resolve_question_limit("smoke", None) == 1
    assert resolve_question_limit("small", None) == 25
    assert resolve_question_limit("large", 7) == 7


def test_resolve_question_limit_rejects_non_positive_override():
    with pytest.raises(ValueError, match="greater than zero"):
        resolve_question_limit("small", 0)


def test_curated_baseline_defaults_to_retrieval_only():
    args = build_parser().parse_args([])

    assert args.semantic is False
    assert args.llm_judge is False
    assert args.retrieval_metrics is True


def test_make_run_id_is_stable_and_safe_for_same_timestamp():
    run_id = make_run_id(
        "FAQ Silver Set",
        "small",
        25,
        now=datetime(2026, 5, 27, 21, 30, 0, tzinfo=UTC),
    )

    assert run_id == "curated_faq_silver_set_small_25q_20260527_213000"


def test_apply_evaluation_env_sets_feature_flags(monkeypatch):
    for key in (
        "ENABLE_SEMANTIC_EVALUATION",
        "ENABLE_SEMANTIC_SIMILARITY",
        "ENABLE_LLM_JUDGE",
        "ENABLE_RETRIEVAL_METRICS",
    ):
        monkeypatch.delenv(key, raising=False)

    apply_evaluation_env(semantic=False, llm_judge=True, retrieval_metrics=True)

    assert os_environ("ENABLE_SEMANTIC_EVALUATION") == "false"
    assert os_environ("ENABLE_SEMANTIC_SIMILARITY") == "false"
    assert os_environ("ENABLE_LLM_JUDGE") == "true"
    assert os_environ("ENABLE_RETRIEVAL_METRICS") == "true"


def os_environ(key: str) -> str:
    import os

    return os.environ[key]


def test_resolve_dataset_path_uses_explicit_path_or_dataset_storage_path():
    explicit = resolve_dataset_path(
        data_dir=Path("/repo/data"),
        dataset_source="manual_curated",
        dataset_id="faq_silver_set",
        dataset_path="custom/dataset.json",
        dataset_storage_path_fn=lambda source, dataset_id: f"evaluation_sets/{source}/{dataset_id}.json",
    )
    default = resolve_dataset_path(
        data_dir=Path("/repo/data"),
        dataset_source="manual_curated",
        dataset_id="faq_silver_set",
        dataset_path=None,
        dataset_storage_path_fn=lambda source, dataset_id: f"evaluation_sets/{source}/{dataset_id}.json",
    )

    assert explicit == Path("custom/dataset.json")
    assert default == Path("/repo/data/evaluation_sets/manual_curated/faq_silver_set.json")


def test_summarize_results_extracts_baseline_scores():
    args = argparse.Namespace(preset="small")
    results = {
        "status": "completed",
        "results_file": "responses.json",
        "metrics_file": "metrics.json",
        "total_questions": 25,
        "successful_evaluations": 24,
        "failed_evaluations": 1,
        "metrics": {
            "summary": {"average_composite_score": 0.72},
            "component_scores": {
                "groundedness_score": {"mean": 4.1},
                "answer_quality_score": {"mean": 3.7},
                "source_document_recall": {"mean": 0.9},
            },
        },
    }

    summary = summarize_results(
        args=args,
        run_id="run-1",
        dataset_path=Path("data/evaluation_sets/manual_curated/faq_silver_set.json"),
        output_root=Path("data/rag_evaluations/curated_baselines"),
        question_limit=25,
        results=results,
    )

    assert summary["status"] == "completed"
    assert summary["run_id"] == "run-1"
    assert summary["groundedness_score_mean"] == 4.1
    assert summary["answer_quality_score_mean"] == 3.7
    assert summary["source_document_recall_mean"] == 0.9


def test_summarize_results_returns_none_for_unscored_disabled_components():
    args = argparse.Namespace(preset="smoke")
    results = {
        "status": "completed",
        "results_file": "responses.json",
        "metrics_file": "metrics.json",
        "total_questions": 1,
        "successful_evaluations": 1,
        "failed_evaluations": 0,
        "metrics": {
            "summary": {"average_composite_score": 1.0},
            "component_scores": {
                "groundedness_score": {"mean": 0.0, "count": 0},
                "answer_quality_score": {"mean": 0.0, "count": 0},
                "source_document_recall": {"mean": 1.0, "count": 1},
            },
        },
    }

    summary = summarize_results(
        args=args,
        run_id="run-1",
        dataset_path=Path("data/evaluation_sets/manual_curated/faq_silver_set.json"),
        output_root=Path("data/rag_evaluations/curated_baselines"),
        question_limit=1,
        results=results,
    )

    assert summary["groundedness_score_mean"] is None
    assert summary["answer_quality_score_mean"] is None
    assert summary["source_document_recall_mean"] == 1.0
