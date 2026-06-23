#!/usr/bin/env python3
"""CLI entry point for Air Canada RAG evaluation."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
from pathlib import Path

from src.qa_evaluation_pipeline.evaluation_orchestrator import EvaluationOrchestrator
from src.qa_evaluation_pipeline.llm_judge import get_default_judge_model
from src.utils.config import settings

logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate CHAIAgent RAG responses against a QA dataset.")
    parser.add_argument("--qa-data-dir", default="generated_qa/air_canada", help="Directory containing QA JSON files.")
    parser.add_argument(
        "--rag-endpoint", default=settings.CHAI_AGENT_BASE_URL, help="CHAIAgent base URL or /rag/search URL."
    )
    parser.add_argument("--doc-type", default="air_canada", help="Dataset/source key.")
    parser.add_argument("--output-dir", default=settings.DEFAULT_RAG_EVAL_OUTPUT_DIR, help="Output directory.")
    parser.add_argument("--evaluation-model", default=get_default_judge_model(), help="LLM judge model.")
    parser.add_argument("--embedding-model", default=settings.DEFAULT_EMBEDDING_MODEL, help="Embedding model.")
    parser.add_argument("--batch-size", type=int, default=settings.EVALUATION_BATCH_SIZE, help="Evaluation batch size.")
    parser.add_argument(
        "--batch-delay", type=float, default=settings.DEFAULT_BATCH_DELAY, help="Delay between batches."
    )
    parser.add_argument("--max-files", type=int, default=None, help="Maximum QA files to load.")
    parser.add_argument("--max-questions", type=int, default=None, help="Maximum questions to evaluate.")
    parser.add_argument("--question-id", action="append", dest="question_ids", help="Question ID to evaluate.")
    return parser.parse_args()


async def run_evaluation(args: argparse.Namespace) -> dict:
    orchestrator = EvaluationOrchestrator(
        rag_endpoint=args.rag_endpoint,
        model_name=args.evaluation_model,
        embedding_model=args.embedding_model,
        output_dir=args.output_dir,
        doc_type=args.doc_type,
    )
    return await orchestrator.run_full_evaluation(
        qa_data_dir=args.qa_data_dir,
        batch_size=args.batch_size,
        max_files=args.max_files,
        batch_delay=args.batch_delay,
        max_questions=args.max_questions,
        question_ids=args.question_ids,
    )


def main() -> None:
    logging.basicConfig(level=settings.DEFAULT_LOG_LEVEL)
    args = parse_args()
    if not Path(args.qa_data_dir).exists():
        raise SystemExit(f"QA data directory does not exist: {args.qa_data_dir}")
    results = asyncio.run(run_evaluation(args))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
