#!/usr/bin/env python3
"""
LLM Judge Evaluator

Implements the active GPT judge path for RAG answer groundedness and answer
quality. Legacy score parsing helpers remain for stored-result compatibility.
"""

import asyncio
import hashlib
import json
import logging
import re
from typing import Any

import httpx
from pydantic import SecretStr, ValidationError

from prompts.prompt_config import EVAL_FOLDER_NAME
from src.libs.prompt_loader import get_prompt_loader, load_prompt
from src.utils.config import settings
from src.utils.models import (
    HybridLLMJudgeResponseModel,
    LLMJudgeScoresModel,
)
from src.utils.retry_utils import retry_rate_limited_api_call

logger = logging.getLogger(__name__)

OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"
OPENAI_MODEL_PREFIXES = ("gpt-", "chatgpt-", "o1", "o3", "o4")
_JUDGE_PARSE_ATTEMPTS = 2


def _safe_float(value: Any) -> float | None:
    """Coerce a JSON-parsed value to float, returning ``None`` on missing or
    non-numeric input. Used by the fallback parse paths so a judge that
    omits a dimension propagates as "not scored" rather than as 0.0.
    """
    if value is None:
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def get_default_judge_model() -> str:
    """Return the preferred judge model for new evaluation runs."""
    return settings.LLM_JUDGE_MODEL or settings.OPENAI_MODEL


def is_openai_judge_model(model_name: str | None) -> bool:
    """Return whether a judge model should be called through OpenAI Responses."""
    if not model_name:
        return False
    normalized = model_name.strip().lower()
    return normalized.startswith(OPENAI_MODEL_PREFIXES)


def create_llm_judge_evaluator(
    model_name: str | None = None,
    temperature: float | None = None,
    agent_name: str = "llm_judge",
) -> "OpenAIResponsesJudgeEvaluator":
    """Create the configured judge implementation.

    The active evaluation path supports OpenAI Responses models only. This keeps
    judging simple and avoids carrying the removed legacy runtime.
    """
    resolved_model = model_name or get_default_judge_model()
    if is_openai_judge_model(resolved_model):
        return OpenAIResponsesJudgeEvaluator(
            model_name=resolved_model,
            temperature=temperature,
            agent_name=agent_name,
        )
    raise RuntimeError(
        "Only OpenAI judge models are supported. Set OPENAI_MODEL or LLM_JUDGE_MODEL to a GPT/OpenAI model."
    )


class LLMJudgeEvaluator:
    """
    Shared parsing and normalization helpers for judge implementations.

    Direct model calls are handled by ``OpenAIResponsesJudgeEvaluator``. This
    base class remains to keep legacy result parsing helpers available for tests,
    stored result compatibility, and future migration utilities.
    """

    def __init__(
        self,
        model_name: str | None = None,
        temperature: float | None = None,
        agent_name: str = "llm_judge",
    ):
        """
        Initialize the LLM judge evaluator.

        Args:
            model_name: Name of the LLM model to use for evaluation (default: from centralized config)
            temperature: Sampling temperature (default: settings.LLM_JUDGE_TEMPERATURE).
            agent_name: Judge identifier for logs and metadata.
        """
        if model_name is None:
            model_name = settings.LLM_JUDGE_MODEL
        self.model_name = model_name
        self.temperature = settings.LLM_JUDGE_TEMPERATURE if temperature is None else temperature
        self.agent_name = agent_name
        self.prompt_hash = self._compute_prompt_hash()

    @staticmethod
    def _compute_prompt_hash() -> str | None:
        """Compute SHA256 hash of the raw judge prompt templates.

        Combines the active groundedness and answer-quality prompt templates.
        Returns ``None`` if either cannot be loaded so judge initialization
        never fails on a hash error.
        """
        try:
            loader = get_prompt_loader()
            prompt_names = (
                f"{EVAL_FOLDER_NAME}/groundedness_judge",
                f"{EVAL_FOLDER_NAME}/answer_quality_judge",
            )
            payload = "\n---\n".join((loader.load_prompt(name).get("prompt") or "") for name in prompt_names)
            return hashlib.sha256(payload.encode("utf-8")).hexdigest()
        except Exception as e:
            logger.warning(f"Failed to compute judge prompt_hash: {e}")
            return None

    @retry_rate_limited_api_call
    async def evaluate(
        self,
        question: str,
        ground_truth: str,
        rag_answer: str,
        conversation_context: str | None = None,
    ) -> dict[str, float | str | None]:
        """
        Reject direct use of the helper base class.

        Args:
            question: The original question asked
            ground_truth: The expected correct answer
            rag_answer: The answer provided by RAG
            conversation_context: Optional retrieved/conversation context for judge implementations that use it.

        Returns:
            Never returns; instantiate ``OpenAIResponsesJudgeEvaluator`` through
            ``create_llm_judge_evaluator`` instead.
        """
        raise RuntimeError("LLMJudgeEvaluator is a parsing helper only; use OpenAIResponsesJudgeEvaluator.")

    def _extract_clean_answer(self, rag_answer: str) -> str:
        """Extract clean answer text from potentially raw JSON RAG response.

        Preference order:
        1. If the string looks like JSON, parse it and extract the ``result`` /
           ``answer`` field so the judge sees actual content rather than
           transport metadata.
        2. Otherwise return the string unchanged.

        Only truncates when the resulting text exceeds
        ``settings.LLM_JUDGE_MAX_ANSWER_CHARS``. The old 2000-char hard cap
        systematically biased completeness scores down for API-sourced answers,
        since a single API JSON response routinely exceeded it.
        """
        try:
            stripped = rag_answer.strip() if isinstance(rag_answer, str) else rag_answer
            if isinstance(stripped, str) and stripped.startswith(("{", "[")):
                extracted = self._extract_content_from_json(stripped)
                if extracted is not None:
                    rag_answer = extracted

            max_chars = settings.LLM_JUDGE_MAX_ANSWER_CHARS
            if isinstance(rag_answer, str) and len(rag_answer) > max_chars:
                logger.warning(
                    f"Truncating long RAG answer from {len(rag_answer)} to {max_chars} characters "
                    "(raise LLM_JUDGE_MAX_ANSWER_CHARS if this is hurting scores)."
                )
                return rag_answer[:max_chars] + "... [truncated]"

            return rag_answer

        except Exception as e:
            logger.warning(f"Error cleaning RAG answer: {e}")
            return rag_answer

    @staticmethod
    def _extract_content_from_json(raw: str) -> str | None:
        """Attempt to parse a raw JSON string and pull out the most meaningful
        textual content for the judge.

        Returns ``None`` if parsing fails or no meaningful field is found, in
        which case callers should fall back to the raw string.
        """
        try:
            parsed = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            # Handle Python-repr dict form (`{'result': ...}`) by swapping quotes
            try:
                parsed = json.loads(raw.replace("'", '"'))
            except (json.JSONDecodeError, ValueError):
                return None

        def _stringify(value: Any) -> str:
            if isinstance(value, str):
                return value
            return json.dumps(value, ensure_ascii=False, indent=2)

        if isinstance(parsed, dict):
            for key in ("answer", "result", "content", "text"):
                if key in parsed and parsed[key] is not None:
                    return _stringify(parsed[key])
            # No known field — stringify the whole dict so the judge still sees
            # structured content rather than transport noise.
            return _stringify(parsed)

        if isinstance(parsed, list):
            return _stringify(parsed)

        return None

    def _parse_evaluation_response(self, response_text: str) -> dict[str, float | str | None]:
        """
        Parse the LLM judge response to extract evaluation scores using Pydantic validation.
        Supports both legacy flat scores and v2 hybrid (nested) scores with fact verification.

        Args:
            response_text: Raw response from the LLM judge

        Returns:
            Dictionary with parsed scores plus ``llm_judge_reasoning``, or
            all-``None`` values on parse failure.
        """
        try:
            # Clean the response text
            cleaned_response = response_text.strip()

            # Try to extract JSON from the response (find the outermost braces)
            json_match = re.search(r"\{.*\}", cleaned_response, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)

                # Standard sanitization
                sanitized_json = ""
                for ch in json_str:
                    if ch in ["\n", "\r", "\t", " "] or ord(ch) >= 32:
                        sanitized_json += ch
                sanitized_json = re.sub(r"[\x00-\x1f]", "", sanitized_json)

                raw_data = json.loads(sanitized_json)

                # Check if this is a v2 hybrid response
                if "evaluation_scores" in raw_data and "extracted_facts" in raw_data:
                    return self._parse_v2_hybrid_response(raw_data)

                # Fallback to legacy validation
                return self._parse_legacy_response(raw_data)

            else:
                logger.warning("No JSON found in LLM judge response")
                return self._get_default_scores()

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON from LLM judge response: {e}")
            return self._get_default_scores()

        except Exception as e:
            logger.error(f"Error parsing LLM judge response: {e}")
            return self._get_default_scores()

    def _parse_v2_hybrid_response(self, raw_data: dict[str, Any]) -> dict[str, float | str | None]:
        """Parse v2 hybrid response with nested scores and fact verification."""
        try:
            # Validate with Hybrid model
            hybrid_model = HybridLLMJudgeResponseModel(**raw_data)
            scores = hybrid_model.evaluation_scores
            facts = hybrid_model.extracted_facts

            accuracy = scores.factual_accuracy

            # --- Cross-Verification ---
            if facts:
                matches = sum(1 for f in facts if f.is_match)
                total_facts = len(facts)
                calculated_accuracy = matches / total_facts if total_facts > 0 else 0.0

                # If LLM score deviates by more than 5%, override it with calculated value
                if abs(accuracy - calculated_accuracy) > 0.05:
                    logger.warning(
                        f"Accuracy Mismatch: LLM gave {accuracy}, facts show {calculated_accuracy}. "
                        "Using calculated accuracy."
                    )
                    accuracy = calculated_accuracy

            return {
                "llm_judge_accuracy": accuracy,
                "llm_judge_completeness": scores.completeness,
                "llm_judge_relevance": scores.relevance,
                "llm_judge_clarity": scores.clarity,
                "llm_judge_reasoning": scores.reasoning,
            }
        except ValidationError as ve:
            logger.warning(f"Hybrid Pydantic validation failed: {ve}")
            # Manual fallback from raw_data. Missing values come through as
            # ``None`` so _validate_scores preserves them instead of scoring 0.0.
            scores_raw = raw_data.get("evaluation_scores", {})
            reasoning = scores_raw.get("reasoning") if isinstance(scores_raw, dict) else None
            return {
                "llm_judge_accuracy": _safe_float(scores_raw.get("factual_accuracy")),
                "llm_judge_completeness": _safe_float(scores_raw.get("completeness")),
                "llm_judge_relevance": _safe_float(scores_raw.get("relevance")),
                "llm_judge_clarity": _safe_float(scores_raw.get("clarity")),
                "llm_judge_reasoning": reasoning if isinstance(reasoning, str) else None,
            }

    def _parse_legacy_response(self, raw_data: dict[str, Any]) -> dict[str, float | str | None]:
        """Parse legacy v1 flat response."""
        try:
            scores_model = LLMJudgeScoresModel(**raw_data)
            return {
                "llm_judge_accuracy": scores_model.factual_accuracy,
                "llm_judge_completeness": scores_model.completeness,
                "llm_judge_relevance": scores_model.relevance,
                "llm_judge_clarity": scores_model.clarity,
                "llm_judge_reasoning": scores_model.reasoning,
            }
        except ValidationError:
            reasoning = raw_data.get("reasoning")
            return {
                "llm_judge_accuracy": _safe_float(raw_data.get("factual_accuracy")),
                "llm_judge_completeness": _safe_float(raw_data.get("completeness")),
                "llm_judge_relevance": _safe_float(raw_data.get("relevance")),
                "llm_judge_clarity": _safe_float(raw_data.get("clarity")),
                "llm_judge_reasoning": reasoning if isinstance(reasoning, str) else None,
            }

    def _validate_scores(self, scores: dict[str, float | None]) -> dict[str, float | None]:
        """
        Validate and normalize evaluation scores.

        Args:
            scores: Raw scores from parsing. Values may be ``None`` to signal
                that the judge failed to produce a score for that dimension.

        Returns:
            Validated and normalized scores. ``None`` values are preserved so
            the composite scorer can re-weight the remaining dimensions
            instead of treating a judge failure as a zero.
        """
        validated: dict[str, float | None] = {}

        required_keys = [
            "llm_judge_accuracy",
            "llm_judge_completeness",
            "llm_judge_relevance",
            "llm_judge_clarity",
        ]

        for key in required_keys:
            score = scores.get(key)

            if score is None:
                validated[key] = None
                continue

            # Ensure score is numeric
            try:
                score = float(score)
            except (ValueError, TypeError):
                logger.warning(f"Invalid score for {key}: {score}, marking as None")
                validated[key] = None
                continue

            # Clamp to valid range [0, 1]
            validated[key] = max(0.0, min(1.0, score))

        return validated

    def _get_default_scores(self) -> dict[str, float | str | None]:
        """Return all-``None`` scores, used when the judge cannot produce a result.

        Using ``None`` (not 0.0) so missed/failed judgments propagate as "not
        scored" through the composite scorer, which re-weights the remaining
        present components. Treating judge failures as 0.0 was silently
        depressing aggregate scores whenever the judge timed out or returned
        malformed JSON.
        """
        return {
            "groundedness_score": None,
            "answer_quality_score": None,
            "groundedness_normalized": None,
            "answer_quality_normalized": None,
            "groundedness_reasoning": None,
            "answer_quality_reasoning": None,
            "llm_judge_accuracy": None,
            "llm_judge_completeness": None,
            "llm_judge_relevance": None,
            "llm_judge_clarity": None,
            "llm_judge_reasoning": None,
        }

    async def batch_evaluate(
        self, questions: list[str], ground_truths: list[str], rag_answers: list[str]
    ) -> list[dict[str, float | str | None]]:
        """
        Evaluate multiple Q&A pairs efficiently.

        Args:
            questions: List of original questions
            ground_truths: List of expected correct answers
            rag_answers: List of answers provided by RAG

        Returns:
            List of evaluation score dictionaries
        """
        if not (len(questions) == len(ground_truths) == len(rag_answers)):
            raise ValueError("All input lists must have the same length")

        # Evaluate each pair
        evaluation_tasks = [
            self.evaluate(q, gt, kb) for q, gt, kb in zip(questions, ground_truths, rag_answers, strict=False)
        ]

        # Run evaluations with controlled concurrency
        batch_size = settings.LLM_JUDGE_BATCH_SIZE  # Use centralized config batch size
        results = []

        for i in range(0, len(evaluation_tasks), batch_size):
            batch = evaluation_tasks[i : i + batch_size]
            batch_results = await asyncio.gather(*batch, return_exceptions=True)

            # Handle exceptions
            for result in batch_results:
                if isinstance(result, BaseException):
                    logger.error(f"Batch evaluation failed: {result}")
                    results.append(self._get_default_scores())
                else:
                    results.append(result)

        return results


class OpenAIResponsesJudgeEvaluator(LLMJudgeEvaluator):
    """Evaluate RAG answers with OpenAI's Responses API."""

    def __init__(
        self,
        model_name: str | None = None,
        temperature: float | None = None,
        agent_name: str = "llm_judge",
    ) -> None:
        resolved_model = model_name or settings.OPENAI_MODEL
        if not resolved_model:
            raise RuntimeError("OPENAI_MODEL must be set to use the OpenAI judge.")

        api_key = self._secret_value(settings.OPENAI_API_KEY)
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY must be set to use the OpenAI judge.")

        self.model_name = resolved_model
        self.temperature = settings.LLM_JUDGE_TEMPERATURE if temperature is None else temperature
        self.agent_name = agent_name
        self.api_key = api_key
        self.reasoning_effort = settings.OPENAI_REASONING_EFFORT
        self.max_output_tokens = settings.LLM_JUDGE_MAX_OUTPUT_TOKENS
        self.responses_url = OPENAI_RESPONSES_URL
        self.prompt_hash = self._compute_prompt_hash()

    @staticmethod
    def _secret_value(value: SecretStr | str | None) -> str:
        if value is None:
            return ""
        if isinstance(value, SecretStr):
            return value.get_secret_value()
        return str(value)

    @retry_rate_limited_api_call
    async def evaluate(
        self,
        question: str,
        ground_truth: str,
        rag_answer: str,
        conversation_context: str | None = None,
    ) -> dict[str, float | str | None]:
        try:
            actual_answer = self._extract_clean_answer(rag_answer)
            judge_context = conversation_context or question
            groundedness = await self._run_zero_to_five_judge(
                prompt_name=f"{EVAL_FOLDER_NAME}/groundedness_judge",
                conversation_context=judge_context,
                expected_answer=ground_truth,
                actual_answer=actual_answer,
                score_key="groundedness_score",
                reasoning_key="groundedness_reasoning",
            )
            quality = await self._run_zero_to_five_judge(
                prompt_name=f"{EVAL_FOLDER_NAME}/answer_quality_judge",
                conversation_context=judge_context,
                expected_answer=ground_truth,
                actual_answer=actual_answer,
                score_key="answer_quality_score",
                reasoning_key="answer_quality_reasoning",
            )

            groundedness_score = groundedness["groundedness_score"]
            quality_score = quality["answer_quality_score"]
            groundedness_normalized = self._normalize_zero_to_five(groundedness_score)
            quality_normalized = self._normalize_zero_to_five(quality_score)
            groundedness_reasoning = groundedness["groundedness_reasoning"]
            quality_reasoning = quality["answer_quality_reasoning"]

            return {
                "groundedness_score": groundedness_score,
                "answer_quality_score": quality_score,
                "groundedness_normalized": groundedness_normalized,
                "answer_quality_normalized": quality_normalized,
                "groundedness_reasoning": groundedness_reasoning,
                "answer_quality_reasoning": quality_reasoning,
                # Compatibility aliases for older UI/API surfaces until those
                # are fully renamed to the simpler judge vocabulary.
                "llm_judge_accuracy": groundedness_normalized,
                "llm_judge_completeness": quality_normalized,
                "llm_judge_relevance": quality_normalized,
                "llm_judge_clarity": quality_normalized,
                "llm_judge_reasoning": (
                    f"Groundedness: {groundedness_reasoning}\n\nAnswer quality: {quality_reasoning}"
                ),
            }
        except Exception as e:
            logger.exception("OpenAI LLM judge evaluation failed: %s", e)
            return self._get_default_scores()

    async def _run_zero_to_five_judge(
        self,
        *,
        prompt_name: str,
        conversation_context: str,
        expected_answer: str,
        actual_answer: str,
        score_key: str,
        reasoning_key: str,
    ) -> dict[str, float | str | None]:
        prompt = load_prompt(
            prompt_name,
            conversation_context=conversation_context,
            expected_answer=expected_answer,
            actual_answer=actual_answer,
        )
        payload: dict[str, Any] = {
            "model": self.model_name,
            "input": [
                {"role": "system", "content": "You are an exacting evaluator. Return valid JSON only."},
                {"role": "user", "content": prompt.strip()},
            ],
            "reasoning": {"effort": self.reasoning_effort},
            "text": {"format": {"type": "json_object"}},
            "max_output_tokens": self.max_output_tokens,
        }
        errors: list[str] = []
        for attempt in range(1, _JUDGE_PARSE_ATTEMPTS + 1):
            response_data = await self._post_response(payload)
            response_text = self._extract_response_text(response_data)
            if not response_text:
                errors.append(
                    f"attempt {attempt}: no output text for {score_key}; {self._response_summary(response_data)}"
                )
                if attempt < _JUDGE_PARSE_ATTEMPTS:
                    logger.warning("Retrying OpenAI judge after empty response: %s", errors[-1])
                    continue
                raise ValueError("OpenAI judge returned no output text. " + " | ".join(errors))

            parsed = self._parse_zero_to_five_response(response_text, score_key, reasoning_key)
            if parsed.get(score_key) is not None:
                return parsed

            errors.append(
                f"attempt {attempt}: could not parse {score_key}; {self._response_summary(response_data)}"
            )
            if attempt < _JUDGE_PARSE_ATTEMPTS:
                logger.warning("Retrying OpenAI judge after unparseable response: %s", errors[-1])
                continue
            raise ValueError("OpenAI judge response was not parseable. " + " | ".join(errors))

        return {score_key: None, reasoning_key: None}

    def _parse_zero_to_five_response(
        self,
        response_text: str,
        score_key: str,
        reasoning_key: str,
    ) -> dict[str, float | str | None]:
        try:
            json_match = re.search(r"\{.*\}", response_text.strip(), re.DOTALL)
            if not json_match:
                raise ValueError("no JSON object found")
            raw_data = json.loads(json_match.group(0))
            return {
                score_key: self._coerce_zero_to_five(raw_data.get(score_key)),
                reasoning_key: raw_data.get(reasoning_key) if isinstance(raw_data.get(reasoning_key), str) else None,
            }
        except Exception as exc:
            logger.warning("Failed to parse %s response: %s", score_key, exc)
            return {score_key: None, reasoning_key: None}

    @staticmethod
    def _coerce_zero_to_five(value: Any) -> float | None:
        if value is None:
            return None
        try:
            score = float(value)
        except (TypeError, ValueError):
            return None
        return max(0.0, min(5.0, score))

    @classmethod
    def _normalize_zero_to_five(cls, value: Any) -> float | None:
        score = cls._coerce_zero_to_five(value)
        if score is None:
            return None
        return score / 5.0

    @staticmethod
    def _response_summary(response_data: dict[str, Any]) -> str:
        output = response_data.get("output") or []
        output_types = [item.get("type") for item in output if isinstance(item, dict)]
        content_types: list[str] = []
        for item in output:
            if not isinstance(item, dict):
                continue
            for part in item.get("content", []) or []:
                if isinstance(part, dict) and isinstance(part.get("type"), str):
                    content_types.append(part["type"])
        return (
            f"status={response_data.get('status')!r}, "
            f"incomplete_details={response_data.get('incomplete_details')!r}, "
            f"output_types={output_types!r}, content_types={content_types!r}"
        )

    async def _post_response(self, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=settings.DEFAULT_REQUEST_TIMEOUT) as client:
            response = await client.post(self.responses_url, headers=headers, json=payload)

        if response.status_code >= 400:
            request_id = response.headers.get("x-request-id")
            try:
                error = response.json().get("error", {})
                message = error.get("message") or str(error)
            except Exception:
                message = response.text[:500]
            raise RuntimeError(
                f"OpenAI Responses API failed with status {response.status_code}"
                f" request_id={request_id}: {message}"
            )

        return response.json()

    @staticmethod
    def _extract_response_text(response_data: dict[str, Any]) -> str:
        output_text = response_data.get("output_text")
        if isinstance(output_text, str) and output_text.strip():
            return output_text

        chunks: list[str] = []
        for item in response_data.get("output", []) or []:
            if not isinstance(item, dict):
                continue
            for part in item.get("content", []) or []:
                if not isinstance(part, dict):
                    continue
                if part.get("type") in {"output_text", "text"} and isinstance(part.get("text"), str):
                    chunks.append(part["text"])
        return "".join(chunks)
