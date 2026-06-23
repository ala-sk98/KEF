import json
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import SecretStr, ValidationError

import src.qa_evaluation_pipeline.llm_judge as llm_judge_module
from src.qa_evaluation_pipeline.llm_judge import (
    LLMJudgeEvaluator,
    OpenAIResponsesJudgeEvaluator,
    create_llm_judge_evaluator,
    get_default_judge_model,
)


@pytest.fixture
def evaluator() -> LLMJudgeEvaluator:
    return LLMJudgeEvaluator(model_name="gpt-5.5")


class TestLLMJudgeEvaluatorHelpers:
    def test_init_is_openai_independent(self, evaluator):
        assert evaluator.model_name == "gpt-5.5"
        assert evaluator.agent_name == "llm_judge"

    def test_extract_clean_answer_exceptions(self, evaluator):
        class BadObject:
            def strip(self):
                raise Exception("Simulated Error")

            def __str__(self):
                raise Exception("Simulated Error")

        bad_obj = BadObject()
        assert evaluator._extract_clean_answer(bad_obj) == bad_obj

    def test_extract_clean_answer_edge_cases(self, evaluator):
        from src.utils.config import settings

        payload = '{"result": "Latitude fare with a same-day change option"}'
        cleaned = evaluator._extract_clean_answer(payload)
        assert "Latitude fare" in cleaned
        assert "[truncated]" not in cleaned

        long_content = "a" * (settings.LLM_JUDGE_MAX_ANSWER_CHARS + 100)
        long_answer = '{"result": "' + long_content + '"}'
        cleaned_long = evaluator._extract_clean_answer(long_answer)
        assert cleaned_long.endswith("... [truncated]")
        assert len(cleaned_long) <= settings.LLM_JUDGE_MAX_ANSWER_CHARS + len("... [truncated]")

        medium_answer = '{"result": "' + ("x" * 5000) + '"}'
        cleaned_medium = evaluator._extract_clean_answer(medium_answer)
        assert "[truncated]" not in cleaned_medium

    def test_parse_evaluation_response_exceptions(self, evaluator):
        module_name = evaluator.__class__.__module__
        with patch(f"{module_name}.LLMJudgeScoresModel") as MockModel:
            MockModel.side_effect = ValidationError.from_exception_data("Test", [])
            response_text = '{"factual_accuracy": 0.5, "completeness": 0.5}'
            scores = evaluator._parse_evaluation_response(response_text)
            assert scores["llm_judge_accuracy"] == 0.5

        response_text = '{"factual_accuracy": 0.5, '
        scores = evaluator._parse_evaluation_response(response_text)
        assert scores["llm_judge_accuracy"] is None

        with patch("re.search", side_effect=Exception("Regex Error")):
            scores = evaluator._parse_evaluation_response("{}")
            assert scores["llm_judge_accuracy"] is None

        scores = evaluator._parse_evaluation_response("Just some text")
        assert scores["llm_judge_accuracy"] is None

    def test_validate_scores_exceptions(self, evaluator):
        scores = {"llm_judge_accuracy": "invalid_float"}
        validated = evaluator._validate_scores(scores)
        assert validated["llm_judge_accuracy"] is None

    @pytest.mark.asyncio
    async def test_batch_evaluate_exceptions(self, evaluator):
        with pytest.raises(ValueError):
            await evaluator.batch_evaluate(["q1"], ["t1"], [])

        with patch.object(evaluator, "evaluate", new_callable=AsyncMock) as mock_evaluate:

            async def side_effect(q, gt, ka):
                if q == "q2":
                    raise Exception("Task Failed")
                if q == "q1":
                    return {"score": 1.0}
                return {"score": 0.5}

            mock_evaluate.side_effect = side_effect

            results = await evaluator.batch_evaluate(["q1", "q2", "q3"], ["t1", "t2", "t3"], ["a1", "a2", "a3"])

            assert results[0] == {"score": 1.0}
            assert results[1] == evaluator._get_default_scores()
            assert results[2] == {"score": 0.5}

    @pytest.mark.asyncio
    async def test_base_evaluate_rejects_direct_use(self, evaluator):
        with pytest.raises(RuntimeError, match="parsing helper"):
            await evaluator.evaluate("q", "gt", "ans")


class TestOpenAIResponsesJudgeEvaluator:
    def _configure_openai(self, monkeypatch):
        monkeypatch.setattr(llm_judge_module.settings, "OPENAI_API_KEY", SecretStr("test-key"))
        monkeypatch.setattr(llm_judge_module.settings, "OPENAI_MODEL", "gpt-5.5")
        monkeypatch.setattr(llm_judge_module.settings, "OPENAI_REASONING_EFFORT", "xhigh")
        monkeypatch.setattr(llm_judge_module.settings, "OPENAI_MAX_OUTPUT_TOKENS", 128)
        monkeypatch.setattr(llm_judge_module.settings, "LLM_JUDGE_MAX_OUTPUT_TOKENS", 16384)

    def test_default_judge_model_prefers_judge_model(self, monkeypatch):
        self._configure_openai(monkeypatch)
        monkeypatch.setattr(llm_judge_module.settings, "LLM_JUDGE_MODEL", "gpt-5.5-judge")

        assert get_default_judge_model() == "gpt-5.5-judge"

    def test_factory_uses_openai_for_gpt_model(self, monkeypatch):
        self._configure_openai(monkeypatch)

        evaluator = create_llm_judge_evaluator(model_name="gpt-5.5")

        assert isinstance(evaluator, OpenAIResponsesJudgeEvaluator)
        assert evaluator.model_name == "gpt-5.5"

    def test_factory_rejects_non_openai_model(self, monkeypatch):
        self._configure_openai(monkeypatch)

        with pytest.raises(RuntimeError, match="Only OpenAI judge models"):
            create_llm_judge_evaluator(model_name="claude-test")

    @pytest.mark.asyncio
    async def test_openai_evaluate_posts_responses_payload(self, monkeypatch):
        self._configure_openai(monkeypatch)
        evaluator = OpenAIResponsesJudgeEvaluator(model_name="gpt-5.5")
        responses = [
            {"groundedness_score": 4, "groundedness_reasoning": "Supported by the expected answer."},
            {"answer_quality_score": 3, "answer_quality_reasoning": "Useful but too indirect."},
        ]
        mock_post = AsyncMock(
            side_effect=[
                {"output": [{"content": [{"type": "output_text", "text": json.dumps(response)}]}]}
                for response in responses
            ]
        )
        monkeypatch.setattr(evaluator, "_post_response", mock_post)

        scores = await evaluator.evaluate("q", "gt", "rag", conversation_context="conversation block")

        assert mock_post.call_count == 2
        first_payload = mock_post.call_args_list[0].args[0]
        second_payload = mock_post.call_args_list[1].args[0]
        assert first_payload["model"] == "gpt-5.5"
        assert first_payload["reasoning"]["effort"] == "xhigh"
        assert first_payload["text"]["format"]["type"] == "json_object"
        assert first_payload["max_output_tokens"] == 16384
        assert "groundedness_score" in first_payload["input"][1]["content"]
        assert "conversation block" in first_payload["input"][1]["content"]
        assert "conversation block" in second_payload["input"][1]["content"]
        assert scores["groundedness_score"] == 4
        assert scores["answer_quality_score"] == 3
        assert scores["llm_judge_accuracy"] == 0.8
        assert scores["llm_judge_completeness"] == 0.6
        assert scores["llm_judge_reasoning"] == (
            "Groundedness: Supported by the expected answer.\n\nAnswer quality: Useful but too indirect."
        )

    @pytest.mark.asyncio
    async def test_openai_evaluate_retries_empty_judge_response(self, monkeypatch):
        self._configure_openai(monkeypatch)
        evaluator = OpenAIResponsesJudgeEvaluator(model_name="gpt-5.5")
        mock_post = AsyncMock(
            side_effect=[
                {"status": "completed", "output": [{"type": "reasoning"}]},
                {
                    "output": [
                        {
                            "content": [
                                {
                                    "type": "output_text",
                                    "text": json.dumps(
                                        {
                                            "groundedness_score": 4,
                                            "groundedness_reasoning": "Supported by the context.",
                                        }
                                    ),
                                }
                            ]
                        }
                    ]
                },
                {
                    "output": [
                        {
                            "content": [
                                {
                                    "type": "output_text",
                                    "text": json.dumps(
                                        {
                                            "answer_quality_score": 5,
                                            "answer_quality_reasoning": "Direct and complete.",
                                        }
                                    ),
                                }
                            ]
                        }
                    ]
                },
            ]
        )
        monkeypatch.setattr(evaluator, "_post_response", mock_post)

        scores = await evaluator.evaluate("q", "gt", "rag", conversation_context="conversation block")

        assert mock_post.call_count == 3
        assert scores["groundedness_score"] == 4
        assert scores["answer_quality_score"] == 5
        assert scores["groundedness_normalized"] == 0.8
        assert scores["answer_quality_normalized"] == 1.0


class TestLLMJudgeDefaultScores:
    def test_default_scores_are_none(self, evaluator):
        scores = evaluator._get_default_scores()
        assert scores["groundedness_score"] is None
        assert scores["answer_quality_score"] is None
        assert scores["groundedness_normalized"] is None
        assert scores["answer_quality_normalized"] is None
        assert scores["llm_judge_accuracy"] is None
        assert scores["llm_judge_completeness"] is None
        assert scores["llm_judge_relevance"] is None
        assert scores["llm_judge_clarity"] is None
        assert scores["llm_judge_reasoning"] is None

    def test_default_scores_has_all_criteria(self, evaluator):
        scores = evaluator._get_default_scores()
        expected_keys = {
            "groundedness_score",
            "answer_quality_score",
            "groundedness_normalized",
            "answer_quality_normalized",
            "groundedness_reasoning",
            "answer_quality_reasoning",
            "llm_judge_accuracy",
            "llm_judge_completeness",
            "llm_judge_relevance",
            "llm_judge_clarity",
            "llm_judge_reasoning",
        }
        assert set(scores.keys()) == expected_keys


class TestLLMJudgeReasoningParsing:
    def test_legacy_parse_success_extracts_reasoning(self, evaluator):
        payload = json.dumps(
            {
                "factual_accuracy": 0.8,
                "completeness": 0.7,
                "relevance": 0.9,
                "clarity": 0.6,
                "reasoning": "Answer correctly states the change policy.",
            }
        )
        scores = evaluator._parse_evaluation_response(payload)
        assert scores["llm_judge_reasoning"] == "Answer correctly states the change policy."

    def test_legacy_parse_fallback_extracts_reasoning(self, evaluator):
        module_name = evaluator.__class__.__module__
        with patch(f"{module_name}.LLMJudgeScoresModel") as MockModel:
            MockModel.side_effect = ValidationError.from_exception_data("Test", [])
            payload = json.dumps(
                {
                    "factual_accuracy": 0.5,
                    "completeness": 0.5,
                    "reasoning": "Partial match.",
                }
            )
            scores = evaluator._parse_evaluation_response(payload)
            assert scores["llm_judge_reasoning"] == "Partial match."

    def test_v2_hybrid_parse_success_extracts_nested_reasoning(self, evaluator):
        payload = json.dumps(
            {
                "evaluation_scores": {
                    "factual_accuracy": 0.9,
                    "completeness": 0.8,
                    "relevance": 0.9,
                    "clarity": 0.7,
                    "reasoning": "All key facts present.",
                },
                "extracted_facts": [],
            }
        )
        scores = evaluator._parse_evaluation_response(payload)
        assert scores["llm_judge_reasoning"] == "All key facts present."

    def test_v2_hybrid_parse_fallback_extracts_nested_reasoning(self, evaluator):
        module_name = evaluator.__class__.__module__
        with patch(f"{module_name}.HybridLLMJudgeResponseModel") as MockModel:
            MockModel.side_effect = ValidationError.from_exception_data("Test", [])
            payload = json.dumps(
                {
                    "evaluation_scores": {
                        "factual_accuracy": 0.5,
                        "reasoning": "Fallback reasoning.",
                    },
                    "extracted_facts": [],
                }
            )
            scores = evaluator._parse_evaluation_response(payload)
            assert scores["llm_judge_reasoning"] == "Fallback reasoning."

    def test_missing_reasoning_is_none(self, evaluator):
        payload = json.dumps(
            {
                "factual_accuracy": 0.5,
                "completeness": 0.5,
                "relevance": 0.5,
                "clarity": 0.5,
            }
        )
        scores = evaluator._parse_evaluation_response(payload)
        assert scores["llm_judge_reasoning"] is None


class TestParseEvaluationResponseSanitization:
    def test_json_escape_sequences_survive_sanitization(self, evaluator):
        reasoning = "line1\nline2\twith\\backslash\rend"
        response_text = json.dumps(
            {
                "factual_accuracy": 0.8,
                "completeness": 0.7,
                "relevance": 0.9,
                "clarity": 0.85,
                "reasoning": reasoning,
            }
        )

        scores = evaluator._parse_evaluation_response(response_text)

        assert scores["llm_judge_accuracy"] == 0.8
        assert scores["llm_judge_reasoning"] == reasoning

    def test_backslash_only_escapes_preserved(self, evaluator):
        reasoning = "C:\\Users\\Public"
        response_text = json.dumps(
            {
                "factual_accuracy": 0.5,
                "completeness": 0.5,
                "relevance": 0.5,
                "clarity": 0.5,
                "reasoning": reasoning,
            }
        )

        scores = evaluator._parse_evaluation_response(response_text)

        assert scores["llm_judge_reasoning"] == reasoning
