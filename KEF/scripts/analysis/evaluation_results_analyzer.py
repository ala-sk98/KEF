#!/usr/bin/env python3
"""
Evaluation Results Analyzer

Analyzes the output from the QA evaluation pipeline to provide insights on:
- Success/failure rates
- Missing LLM judge scores
- Composite score statistics
- Component score breakdowns
- Step failure analysis
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def load_evaluation_results(results_dir: str) -> tuple[dict, dict]:
    """
    Load responses.json and metrics.json from evaluation results directory.

    Args:
        results_dir: Directory containing evaluation results

    Returns:
        Tuple of (responses_data, metrics_data)
    """
    results_path = Path(results_dir)

    responses_file = results_path / "responses.json"
    metrics_file = results_path / "metrics.json"

    if not responses_file.exists():
        raise FileNotFoundError(f"responses.json not found in {results_dir}")

    with open(responses_file, encoding="utf-8") as f:
        responses_data = json.load(f)

    metrics_data = None
    if metrics_file.exists():
        with open(metrics_file, encoding="utf-8") as f:
            metrics_data = json.load(f)

    return responses_data, metrics_data


def analyze_step_failures(individual_results: list[dict]) -> dict:
    """
    Analyze step-level failures across all evaluations.

    Args:
        individual_results: List of individual evaluation results

    Returns:
        Dictionary with step failure analysis
    """
    step_failures = {}
    total_evaluations = len(individual_results)

    for result in individual_results:
        step_results = result.get("step_results", {})

        for step_name, step_data in step_results.items():
            if step_data.get("status") == "error":
                if step_name not in step_failures:
                    step_failures[step_name] = {"count": 0, "errors": []}

                step_failures[step_name]["count"] += 1
                error_msg = step_data.get("error_message", "Unknown error")

                # Extract just the key part of the error
                if "429" in error_msg:
                    error_key = "429 RESOURCE_EXHAUSTED (Rate Limit)"
                elif "timeout" in error_msg.lower():
                    error_key = "Timeout"
                elif "connection" in error_msg.lower():
                    error_key = "Connection Error"
                else:
                    error_key = error_msg[:100]

                step_failures[step_name]["errors"].append(error_key)

    # Count unique errors per step
    for step_name in step_failures:
        errors = step_failures[step_name]["errors"]
        error_counts = {}
        for error in errors:
            error_counts[error] = error_counts.get(error, 0) + 1

        step_failures[step_name]["error_breakdown"] = sorted(error_counts.items(), key=lambda x: x[1], reverse=True)
        step_failures[step_name]["percentage"] = (
            (step_failures[step_name]["count"] / total_evaluations * 100) if total_evaluations else 0.0
        )

    return step_failures


def analyze_missing_components(individual_results: list[dict]) -> dict:
    """
    Analyze missing score components across evaluations.

    Args:
        individual_results: List of individual evaluation results

    Returns:
        Dictionary with missing component analysis
    """
    missing_analysis = {
        "llm_judge_accuracy": 0,
        "llm_judge_completeness": 0,
        "llm_judge_relevance": 0,
        "semantic_similarity": 0,
        "retrieval_metrics": 0,
    }

    total = len(individual_results)

    for result in individual_results:
        scores = result.get("evaluation_scores", {})

        if scores.get("llm_judge_accuracy") is None:
            missing_analysis["llm_judge_accuracy"] += 1
        if scores.get("llm_judge_completeness") is None:
            missing_analysis["llm_judge_completeness"] += 1
        if scores.get("llm_judge_relevance") is None:
            missing_analysis["llm_judge_relevance"] += 1
        if scores.get("semantic_similarity") is None:
            missing_analysis["semantic_similarity"] += 1
        if not scores.get("retrieval_metrics"):
            missing_analysis["retrieval_metrics"] += 1

    # Convert to percentages
    for component in missing_analysis:
        count = missing_analysis[component]
        missing_analysis[component] = {"count": count, "percentage": (count / total * 100) if total > 0 else 0}

    return missing_analysis


def calculate_score_statistics(individual_results: list[dict], score_field: str) -> dict:
    """
    Calculate statistics for a specific score field.

    Args:
        individual_results: List of individual evaluation results
        score_field: Field name to analyze (e.g., 'composite_score', 'semantic_similarity')

    Returns:
        Dictionary with statistics
    """
    scores = []

    for result in individual_results:
        if score_field == "composite_score":
            score = result.get("evaluation_scores", {}).get("composite_score")
        else:
            score = result.get("evaluation_scores", {}).get(score_field)

        if score is not None and isinstance(score, (int, float)):
            scores.append(float(score))

    if not scores:
        return {"count": 0, "mean": 0.0, "median": 0.0, "min": 0.0, "max": 0.0, "std_dev": 0.0}

    import statistics

    return {
        "count": len(scores),
        "mean": statistics.mean(scores),
        "median": statistics.median(scores),
        "min": min(scores),
        "max": max(scores),
        "std_dev": statistics.stdev(scores) if len(scores) > 1 else 0.0,
    }


def print_analysis_report(responses_data: dict, metrics_data: dict | None):
    """
    Print a comprehensive analysis report of evaluation results.

    Args:
        responses_data: Data from responses.json
        metrics_data: Data from metrics.json (optional)
    """
    individual_results = responses_data.get("individual_results", [])
    total = len(individual_results)

    if total == 0:
        print("\n[WARNING] No evaluation results found!")
        return

    # Count success/failures
    successful = sum(1 for r in individual_results if r.get("status") == "success")
    failed = sum(1 for r in individual_results if r.get("status") == "error")

    print("\n" + "=" * 80)
    print("EVALUATION RESULTS ANALYSIS")
    print("=" * 80)

    # Overall Summary
    print("\n[OVERALL SUMMARY]")
    print(f"Total Evaluations:        {total:,}")
    print(f"Successful:               {successful:,} ({successful / total * 100:.1f}%)")
    print(f"Failed:                   {failed:,} ({failed / total * 100:.1f}%)")

    # Composite Score Statistics
    print("\n[COMPOSITE SCORE STATISTICS]")
    if metrics_data and "summary" in metrics_data:
        summary = metrics_data["summary"]
        print(f"Average Score:            {summary.get('average_composite_score', 0):.3f}")
        print(f"Median Score:             {summary.get('median_composite_score', 0):.3f}")
        print(f"Pass Rate (>0.7):         {summary.get('pass_rate_threshold_0_7', 0) * 100:.1f}%")
    else:
        comp_stats = calculate_score_statistics(individual_results, "composite_score")
        print(f"Average Score:            {comp_stats['mean']:.3f}")
        print(f"Median Score:             {comp_stats['median']:.3f}")
        print(f"Min Score:                {comp_stats['min']:.3f}")
        print(f"Max Score:                {comp_stats['max']:.3f}")
        print(f"Std Deviation:            {comp_stats['std_dev']:.3f}")

    # Missing Component Analysis
    print("\n[MISSING SCORE COMPONENTS]")
    missing = analyze_missing_components(individual_results)

    print(
        f"LLM Judge Accuracy:       {missing['llm_judge_accuracy']['count']:,} missing ({missing['llm_judge_accuracy']['percentage']:.1f}%)"
    )
    print(
        f"LLM Judge Completeness:   {missing['llm_judge_completeness']['count']:,} missing ({missing['llm_judge_completeness']['percentage']:.1f}%)"
    )
    print(
        f"LLM Judge Relevance:      {missing['llm_judge_relevance']['count']:,} missing ({missing['llm_judge_relevance']['percentage']:.1f}%)"
    )
    print(
        f"Semantic Similarity:      {missing['semantic_similarity']['count']:,} missing ({missing['semantic_similarity']['percentage']:.1f}%)"
    )
    print(
        f"Retrieval Metrics:        {missing['retrieval_metrics']['count']:,} missing ({missing['retrieval_metrics']['percentage']:.1f}%)"
    )

    # Step Failure Analysis
    print("\n[STEP FAILURE ANALYSIS]")
    step_failures = analyze_step_failures(individual_results)

    if not step_failures:
        print("No step failures detected!")
    else:
        for step_name, data in sorted(step_failures.items(), key=lambda x: x[1]["count"], reverse=True):
            print(f"\n  {step_name}:")
            print(f"    Failures: {data['count']:,} ({data['percentage']:.1f}%)")
            print("    Common Errors:")
            for error, count in data["error_breakdown"][:3]:  # Top 3 errors
                print(f"      - {error}: {count} times")

    # Component Score Breakdown
    print("\n[COMPONENT SCORE BREAKDOWN]")
    if metrics_data and "component_scores" in metrics_data:
        comp_scores = metrics_data["component_scores"]
        print(f"Semantic Similarity:      {comp_scores.get('semantic_similarity', {}).get('mean', 0):.3f}")
        print(f"LLM Judge Accuracy:       {comp_scores.get('llm_judge_accuracy', {}).get('mean', 0):.3f}")
        print(f"LLM Judge Completeness:   {comp_scores.get('llm_judge_completeness', {}).get('mean', 0):.3f}")
        print(f"LLM Judge Relevance:      {comp_scores.get('llm_judge_relevance', {}).get('mean', 0):.3f}")
    else:
        sem_stats = calculate_score_statistics(individual_results, "semantic_similarity")
        acc_stats = calculate_score_statistics(individual_results, "llm_judge_accuracy")
        comp_stats = calculate_score_statistics(individual_results, "llm_judge_completeness")
        rel_stats = calculate_score_statistics(individual_results, "llm_judge_relevance")

        print(f"Semantic Similarity:      {sem_stats['mean']:.3f}")
        print(f"LLM Judge Accuracy:       {acc_stats['mean']:.3f} ({acc_stats['count']} evaluated)")
        print(f"LLM Judge Completeness:   {comp_stats['mean']:.3f} ({comp_stats['count']} evaluated)")
        print(f"LLM Judge Relevance:      {rel_stats['mean']:.3f} ({rel_stats['count']} evaluated)")

    # Recommendations
    print("\n[RECOMMENDATIONS]")
    llm_failure_rate = missing["llm_judge_accuracy"]["percentage"]

    if llm_failure_rate > 20:
        print("[WARNING] High LLM judge failure rate detected!")
        print("  - Reduce --batch-size to 1 or 2")
        print("  - Add --batch-delay 3.0 or higher")
        print("  - Consider re-running failed evaluations")
    elif llm_failure_rate > 10:
        print("[CAUTION] Moderate LLM judge failure rate")
        print("  - Consider reducing --batch-size")
        print("  - Add small --batch-delay (2-3 seconds)")
    else:
        print("[OK] Low failure rate - evaluation quality is good")

    if failed > 0:
        print("\n  To re-run failed evaluations:")
        print("    1. Extract failed question IDs from responses.json")
        print("    2. Use --batch-size 1 --batch-delay 5.0 for safer retry")

    print("\n" + "=" * 80)


def main():
    """Main entry point for the analyzer."""
    parser = argparse.ArgumentParser(
        description="Analyze QA evaluation pipeline results",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Analyze evaluation results
  python scripts/analysis/evaluation_results_analyzer.py

  # Analyze from custom directory
  python scripts/analysis/evaluation_results_analyzer.py --results-dir data/custom_evaluations
        """,
    )

    parser.add_argument(
        "--results-dir",
        type=str,
        default="data/rag_qa_evaluations",
        help="Directory containing evaluation results (default: data/rag_qa_evaluations)",
    )

    args = parser.parse_args()

    try:
        print(f"\nLoading evaluation results from: {args.results_dir}")
        responses_data, metrics_data = load_evaluation_results(args.results_dir)

        print_analysis_report(responses_data, metrics_data)

    except FileNotFoundError as e:
        print(f"\n[ERROR] {e}")
        print("Make sure you have run the evaluation pipeline first.")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"\n[ERROR] Invalid JSON in results files: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Unexpected error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
