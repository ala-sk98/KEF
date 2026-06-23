"""Run repeatable Air Canada curated RAG evaluation baselines."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PRESETS = {
    "smoke": 1,
    "small": 25,
    "medium": 50,
    "large": 250,
}

_SAFE_ID_PATTERN = re.compile(r"[^a-zA-Z0-9_-]+")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run a curated Air Canada RAG evaluation baseline.")
    parser.add_argument("--preset", choices=sorted(PRESETS), default="smoke", help="Question-count preset.")
    parser.add_argument("--max-questions", type=int, default=None, help="Override the preset question count.")
    parser.add_argument("--dataset-source", default="manual_curated", help="Dataset source namespace.")
    parser.add_argument("--dataset-id", default="faq_silver_set", help="Normalized evaluation dataset id.")
    parser.add_argument("--dataset-path", default=None, help="Optional explicit dataset JSON path.")
    parser.add_argument("--doc-type", default="air_canada", help="Document/source key for evaluation.")
    parser.add_argument("--rag-endpoint", default=None, help="CHAIAgent base URL or /rag/search URL.")
    parser.add_argument("--evaluation-model", default=None, help="OpenAI judge model. Defaults to OPENAI_MODEL.")
    parser.add_argument("--embedding-model", default=None, help="Embedding model, only used when semantic eval is enabled.")
    parser.add_argument("--output-root", default=None, help="Output root. Defaults to data/rag_evaluations/curated_baselines.")
    parser.add_argument("--run-id", default=None, help="Optional stable run id. Defaults to a timestamped id.")
    parser.add_argument("--batch-size", type=int, default=1, help="Concurrent questions per batch.")
    parser.add_argument("--batch-delay", type=float, default=0.0, help="Delay between batches in seconds.")
    parser.add_argument("--question-id", action="append", dest="question_ids", help="Specific question id to evaluate.")
    parser.add_argument(
        "--semantic",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Enable local semantic similarity. Disabled by default for retrieval-first baselines.",
    )
    parser.add_argument(
        "--llm-judge",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Enable the GPT judge. Disabled by default for retrieval-first baselines.",
    )
    parser.add_argument(
        "--retrieval-metrics",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable retrieval metrics. Enabled by default.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print the resolved configuration without running.")
    return parser


def resolve_question_limit(preset: str, max_questions: int | None) -> int:
    limit = max_questions if max_questions is not None else PRESETS[preset]
    if limit < 1:
        raise ValueError("--max-questions must be greater than zero")
    return limit


def make_run_id(dataset_id: str, preset: str, question_limit: int, now: datetime | None = None) -> str:
    timestamp = (now or datetime.now(UTC)).strftime("%Y%m%d_%H%M%S")
    safe_dataset_id = _SAFE_ID_PATTERN.sub("_", dataset_id.strip()).strip("_").lower() or "dataset"
    return f"curated_{safe_dataset_id}_{preset}_{question_limit}q_{timestamp}"


def apply_evaluation_env(*, semantic: bool, llm_judge: bool, retrieval_metrics: bool) -> None:
    os.environ["ENABLE_SEMANTIC_EVALUATION"] = str(semantic).lower()
    os.environ["ENABLE_SEMANTIC_SIMILARITY"] = str(semantic).lower()
    os.environ["ENABLE_LLM_JUDGE"] = str(llm_judge).lower()
    os.environ["ENABLE_RETRIEVAL_METRICS"] = str(retrieval_metrics).lower()


def resolve_dataset_path(
    *,
    data_dir: Path,
    dataset_source: str,
    dataset_id: str,
    dataset_path: str | None,
    dataset_storage_path_fn: Callable[[str, str], str],
) -> Path:
    if dataset_path:
        return Path(dataset_path)
    return data_dir / dataset_storage_path_fn(dataset_source, dataset_id)


def summarize_results(
    *,
    args: argparse.Namespace,
    run_id: str,
    dataset_path: Path,
    output_root: Path,
    question_limit: int,
    results: dict[str, Any],
) -> dict[str, Any]:
    metrics = results.get("metrics") or {}
    summary = metrics.get("summary") or {}
    components = metrics.get("component_scores") or {}

    def mean_score(key: str) -> float | None:
        value = components.get(key)
        if not isinstance(value, dict):
            return None
        if value.get("count") == 0:
            return None
        mean = value.get("mean")
        return float(mean) if isinstance(mean, int | float) else None

    return {
        "status": results.get("status"),
        "run_id": run_id,
        "preset": args.preset,
        "question_limit": question_limit,
        "dataset_path": str(dataset_path),
        "output_root": str(output_root),
        "results_file": results.get("results_file"),
        "metrics_file": results.get("metrics_file"),
        "total_questions": results.get("total_questions"),
        "successful_evaluations": results.get("successful_evaluations"),
        "failed_evaluations": results.get("failed_evaluations"),
        "average_composite_score": summary.get("average_composite_score"),
        "groundedness_score_mean": mean_score("groundedness_score"),
        "answer_quality_score_mean": mean_score("answer_quality_score"),
        "source_document_recall_mean": mean_score("source_document_recall"),
    }


async def run_baseline(args: argparse.Namespace) -> dict[str, Any]:
    apply_evaluation_env(
        semantic=args.semantic,
        llm_judge=args.llm_judge,
        retrieval_metrics=args.retrieval_metrics,
    )

    from src.qa_evaluation_pipeline.datasets import dataset_storage_path
    from src.qa_evaluation_pipeline.evaluation_orchestrator import EvaluationOrchestrator
    from src.qa_evaluation_pipeline.llm_judge import get_default_judge_model
    from src.utils.config import settings

    question_limit = resolve_question_limit(args.preset, args.max_questions)
    dataset_path = resolve_dataset_path(
        data_dir=settings.DATA_DIR,
        dataset_source=args.dataset_source,
        dataset_id=args.dataset_id,
        dataset_path=args.dataset_path,
        dataset_storage_path_fn=dataset_storage_path,
    )
    output_root = Path(args.output_root) if args.output_root else settings.DATA_DIR / "rag_evaluations/curated_baselines"
    run_id = args.run_id or make_run_id(args.dataset_id, args.preset, question_limit)
    rag_endpoint = args.rag_endpoint or settings.CHAI_AGENT_BASE_URL
    evaluation_model = args.evaluation_model or get_default_judge_model()
    embedding_model = args.embedding_model or settings.DEFAULT_EMBEDDING_MODEL

    resolved_config = {
        "dataset_path": str(dataset_path),
        "doc_type": args.doc_type,
        "preset": args.preset,
        "question_limit": question_limit,
        "rag_endpoint": rag_endpoint,
        "evaluation_model": evaluation_model,
        "output_root": str(output_root),
        "run_id": run_id,
        "batch_size": args.batch_size,
        "batch_delay": args.batch_delay,
        "semantic": args.semantic,
        "llm_judge": args.llm_judge,
        "retrieval_metrics": args.retrieval_metrics,
        "question_ids": args.question_ids,
    }

    if args.dry_run:
        return {"status": "dry_run", **resolved_config}

    if not dataset_path.exists():
        raise FileNotFoundError(f"Evaluation dataset does not exist: {dataset_path}")

    orchestrator = EvaluationOrchestrator(
        rag_endpoint=rag_endpoint,
        model_name=evaluation_model,
        embedding_model=embedding_model,
        output_dir=str(output_root),
        run_id=run_id,
        evaluation_mode="rag",
        doc_type=args.doc_type,
    )
    results = await orchestrator.run_full_evaluation(
        qa_data_dir=str(dataset_path),
        batch_size=args.batch_size,
        batch_delay=args.batch_delay,
        max_questions=question_limit,
        question_ids=args.question_ids,
    )
    return summarize_results(
        args=args,
        run_id=run_id,
        dataset_path=dataset_path,
        output_root=output_root,
        question_limit=question_limit,
        results=results,
    )


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO)
    args = build_parser().parse_args(argv)
    try:
        result = asyncio.run(run_baseline(args))
    except Exception as exc:
        raise SystemExit(f"Baseline run failed: {exc}") from exc
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
