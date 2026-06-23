"""Unit tests for the Air Canada RAG evaluation orchestrator."""

import src.qa_evaluation_pipeline.evaluation_orchestrator as orchestrator_module
from src.qa_evaluation_pipeline.evaluation_orchestrator import EvaluationOrchestrator


def test_disabled_evaluators_are_not_instantiated(monkeypatch):
    monkeypatch.setattr(orchestrator_module, "ENABLE_SEMANTIC_EVALUATION", False)
    monkeypatch.setattr(orchestrator_module, "ENABLE_LLM_JUDGE", False)

    def fail_if_called(*args, **kwargs):
        raise AssertionError("disabled evaluator should not be instantiated")

    monkeypatch.setattr(orchestrator_module, "SemanticEvaluator", fail_if_called)
    monkeypatch.setattr(orchestrator_module, "create_llm_judge_evaluator", fail_if_called)

    orch = EvaluationOrchestrator("http://localhost:9000/rag/search")

    assert orch.semantic_evaluator is None
    assert orch.llm_judge is None


def test_explicit_evaluator_flags_override_environment(monkeypatch):
    monkeypatch.setattr(orchestrator_module, "ENABLE_SEMANTIC_EVALUATION", True)
    monkeypatch.setattr(orchestrator_module, "ENABLE_LLM_JUDGE", True)
    monkeypatch.setattr(orchestrator_module, "ENABLE_RETRIEVAL_METRICS", True)

    def fail_if_called(*args, **kwargs):
        raise AssertionError("disabled evaluator should not be instantiated")

    monkeypatch.setattr(orchestrator_module, "SemanticEvaluator", fail_if_called)
    monkeypatch.setattr(orchestrator_module, "create_llm_judge_evaluator", fail_if_called)

    orch = EvaluationOrchestrator(
        "http://localhost:9000/rag/search",
        enable_semantic_evaluation=False,
        enable_llm_judge=False,
        enable_retrieval_metrics=False,
    )

    assert orch.semantic_evaluator is None
    assert orch.llm_judge is None
    assert orch.enable_retrieval_metrics is False


def test_answer_endpoint_is_used_only_when_answer_scoring_needs_it(monkeypatch):
    monkeypatch.setattr(orchestrator_module.settings, "CHAI_AGENT_ANSWER_URL", "http://localhost:9000/openai")
    monkeypatch.setattr(orchestrator_module, "SemanticEvaluator", lambda embedding_model: object())

    retrieval_only = EvaluationOrchestrator(
        "http://localhost:9000/rag/search",
        enable_semantic_evaluation=False,
        enable_llm_judge=False,
        enable_retrieval_metrics=True,
    )
    answer_scored = EvaluationOrchestrator(
        "http://localhost:9000/rag/search",
        enable_semantic_evaluation=True,
        enable_llm_judge=False,
        enable_retrieval_metrics=True,
    )

    assert retrieval_only.rag_client.answer_endpoint is None
    assert answer_scored.rag_client.answer_endpoint == "http://localhost:9000/openai/v1/chat/completions"


def test_step_tracking_result_defaults():
    orch = EvaluationOrchestrator.__new__(EvaluationOrchestrator)
    orch.doc_type = "air_canada"

    result = orch._create_step_tracking_result(
        {
            "question_id": "doc_q1",
            "document_id": "doc",
            "document_type": "air_canada",
            "question": "What is the baggage rule?",
            "answer": "The baggage rule is documented.",
        }
    )

    assert result["data_source"] == "CHAIAgent RAG"
    assert result["status"] == "pending"
    assert "rag_query" in result["step_results"]
    assert result["evaluation_scores"]["composite_score"] is None


def test_conversation_context_includes_compact_retrieved_context():
    context = EvaluationOrchestrator._create_conversation_context(
        "What is the cancellation policy?",
        [
            {"content": "First source content.", "metadata": {"source_url": "https://example.com/one"}},
            {"content": "Second source content.", "metadata": {}},
            {"content": "x" * 2100, "metadata": {}},
            {"content": "Fourth source content.", "metadata": {}},
            {"content": "Fifth source content.", "metadata": {}},
        ],
    )

    assert "USER QUESTION:\nWhat is the cancellation policy?" in context
    assert "[1] Source: https://example.com/one" in context
    assert "First source content." in context
    assert "Second source content." in context
    assert "... [truncated]" in context
    assert "Fourth source content." in context
    assert "Fifth source content." not in context


def test_error_result_marks_pending_steps_skipped():
    orch = EvaluationOrchestrator.__new__(EvaluationOrchestrator)
    orch.doc_type = "air_canada"

    result = orch._create_error_result(
        {"question_id": "doc_q1", "document_id": "doc", "question": "Q", "answer": "A"},
        "boom",
        processing_time=1.2,
    )

    assert result["status"] == "error"
    assert result["error_message"] == "boom"
    assert all(step["status"] == "skipped" for step in result["step_results"].values())
