"""
Pydantic models for data validation across the application.

All AI outputs, evaluation results, and API responses should use
these models for type safety and validation.
"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _StrippedBaseModel(BaseModel):
    """Shared base for models needing whitespace stripping."""

    model_config = ConfigDict(str_strip_whitespace=True)


# Reusable type for normalized [0, 1] optional scores
NormalizedScore = Annotated[float | None, Field(None, ge=0.0, le=1.0)]
ZeroFiveScore = Annotated[float | None, Field(None, ge=0.0, le=5.0)]

# ============================================================================
# Q&A Generation Models
# ============================================================================


class QAPairModel(_StrippedBaseModel):
    """Model for a complete Q&A pair with quality scores."""

    question: str = Field(..., min_length=5)
    answer: str = Field(..., min_length=1)
    quality_score: float = Field(..., ge=0.0, le=1.0)
    question_clarity: NormalizedScore = None
    answer_quality: NormalizedScore = None
    document_relevance: NormalizedScore = None


class QADocumentResultModel(_StrippedBaseModel):
    """Model for Q&A generation result for a single document."""

    chronicle_id: str = Field(..., min_length=1)
    final_qa_pairs: list[QAPairModel] = Field(default_factory=list)
    quality_summary: dict[str, Any] = Field(default_factory=dict)
    document_relevance: str | None = None
    processing_time: float | None = Field(None, ge=0.0)
    status: Literal["success", "failed", "partial"] = "success"
    error_message: str | None = None

    @model_validator(mode="after")
    def validate_qa_pairs_for_status(self) -> "QADocumentResultModel":
        """Validate that successful results have at least one Q&A pair."""
        if self.status == "success" and not self.final_qa_pairs:
            raise ValueError("Must have at least one Q&A pair for success status")
        return self


# ============================================================================
# QA Pipeline Structured Output Models
# ============================================================================


class GeneratedQAPair(BaseModel):
    """A single Q&A pair as output by the generator agent (no scores)."""

    question: str = Field(..., description="Question from a customer's perspective")
    answer: str = Field(..., description="Answer based solely on document content")


class DocumentRelevance(StrEnum):
    """Document relevance categories for generated Q&A sets."""

    AIR_CANADA_CUSTOMER_SUPPORT = "air_canada_customer_support_relevant"
    NOT_RELEVANT = "not_customer_support_relevant"


class QAGeneratorOutput(BaseModel):
    """Structured output schema for the QA Generator agent."""

    qa_pairs: list[GeneratedQAPair] = Field(..., description="Generated Q&A pairs")
    document_relevance: str = Field(..., description="Customer-support relevance category of the document")


class ScoredQAPair(BaseModel):
    """A Q&A pair with quality score and category assigned by the validator."""

    question: str
    answer: str
    quality_score: float = Field(..., ge=0.0, le=1.0)
    category: Literal["good", "needs_refinement", "duplicate", "hallucinated"]
    issues_detected: list[str] = Field(default_factory=list)
    specific_feedback: str = ""
    similar_to: str = ""
    reason: str = ""


class DocumentAnalysis(BaseModel):
    """Document capacity analysis from the validator."""

    word_count: int = Field(default=0, ge=0)
    estimated_capacity: int = Field(default=10, ge=0)


class QualityCategories(BaseModel):
    """Q&A pairs categorized by quality level."""

    good: list[ScoredQAPair] = Field(default_factory=list)
    needs_refinement: list[ScoredQAPair] = Field(default_factory=list)
    duplicates: list[ScoredQAPair] = Field(default_factory=list)
    hallucinated: list[ScoredQAPair] = Field(default_factory=list)


class QAValidatorOutput(BaseModel):
    """Structured output schema for the QA Validator agent."""

    overall_quality: float = Field(..., ge=0.0, le=1.0, description="Overall quality score")
    questions_by_quality: QualityCategories = Field(
        default_factory=QualityCategories, description="Q&A pairs categorized by quality"
    )
    document_analysis: DocumentAnalysis = Field(
        default_factory=DocumentAnalysis, description="Document capacity analysis"
    )


# ============================================================================
# LLM Judge Models
# ============================================================================


class ExtractedFactModel(BaseModel):
    """Model for a single extracted fact from a RAG answer compared to ground truth."""

    fact_name: str
    ground_truth_value: str | None = None
    rag_answer_value: str | None = None
    is_match: bool


class _QualityScoresBase(BaseModel):
    """Shared base for 4-dimension quality scoring models."""

    factual_accuracy: float = Field(..., ge=0.0, le=1.0)
    completeness: float = Field(..., ge=0.0, le=1.0)
    relevance: float = Field(..., ge=0.0, le=1.0)
    clarity: float = Field(..., ge=0.0, le=1.0)
    reasoning: str | None = None

    def average_score(self) -> float:
        """Calculate average of all scores."""
        return (self.factual_accuracy + self.completeness + self.relevance + self.clarity) / 4.0


class LLMJudgeScoresModel(_QualityScoresBase):
    """Model for LLM judge evaluation scores."""


class HybridLLMJudgeResponseModel(BaseModel):
    """Model for complete LLM judge hybrid response with scores and extracted facts."""

    evaluation_scores: LLMJudgeScoresModel
    extracted_facts: list[ExtractedFactModel] = Field(default_factory=list)
    explanation: str | None = None
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class LLMJudgeResponseModel(BaseModel):
    """Model for complete LLM judge response."""

    scores: LLMJudgeScoresModel
    explanation: str | None = None
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


# ============================================================================
# Evaluation Results Models
# ============================================================================


class EvaluationScoresModel(BaseModel):
    """Model for all evaluation scores."""

    groundedness_score: ZeroFiveScore = None
    answer_quality_score: ZeroFiveScore = None
    groundedness_normalized: NormalizedScore = None
    answer_quality_normalized: NormalizedScore = None
    semantic_similarity: NormalizedScore = None
    llm_judge_accuracy: NormalizedScore = None
    llm_judge_completeness: NormalizedScore = None
    llm_judge_relevance: NormalizedScore = None
    llm_judge_clarity: NormalizedScore = None
    retrieval_precision_k: NormalizedScore = None
    retrieval_recall_k: NormalizedScore = None
    retrieval_map: NormalizedScore = None
    retrieval_mrr: NormalizedScore = None
    retrieval_ndcg: NormalizedScore = None
    composite_score: NormalizedScore = None
    # Fraction of expected composite components that produced a score
    # (1.0 = fully scored; 0.5 = half the inputs were missing). Lets us
    # distinguish "low score" from "low confidence" downstream.
    score_completeness_percent: NormalizedScore = None


class EvaluationResultModel(_StrippedBaseModel):
    """Model for a single evaluation result."""

    question_id: str = Field(..., min_length=1)
    original_question: str = Field(..., min_length=1)
    ground_truth_answer: str = Field(..., min_length=1)
    rag_answer: str = Field(default="")
    evaluation_scores: EvaluationScoresModel
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    processing_time: float | None = Field(None, ge=0.0)
    status: Literal["success", "failed", "partial", "pending", "error"] = "success"
    error_message: str | None = None


class BatchEvaluationResultModel(BaseModel):
    """Model for batch evaluation results."""

    individual_results: list[EvaluationResultModel] = Field(default_factory=list)
    evaluation_metadata: dict[str, Any] = Field(default_factory=dict)
    total_processed: int = Field(default=0, ge=0)
    successful: int = Field(default=0, ge=0)
    failed: int = Field(default=0, ge=0)
    average_composite_score: NormalizedScore = None
    # Reproducibility metadata. Populated by the orchestrator at run-start so
    # any historical batch can be linked back to the exact judge configuration
    # that produced it.
    llm_judge_model_name: str | None = None
    llm_judge_model_version: str | None = None
    prompt_hash: str | None = None
    config_snapshot: dict[str, Any] | None = None


# ============================================================================
# Configuration Models
# ============================================================================


class QAGeneratorConfigModel(BaseModel):
    """Validated configuration for Q&A generator."""

    model_config = ConfigDict(validate_assignment=True)

    model_name: str = Field(default="gpt-5.5")
    questions_per_document: int = Field(default=10, ge=1, le=50)
    overall_quality_threshold: float = Field(default=0.8, ge=0.0, le=1.0)
    min_question_clarity: float = Field(default=0.9, ge=0.0, le=1.0)
    min_answer_accuracy: float = Field(default=0.8, ge=0.0, le=1.0)
    max_concurrency: int = Field(default=10, ge=1, le=100)
    parallel_batch_size: int = Field(default=3, ge=1, le=20)
    max_retries: int = Field(default=3, ge=0, le=10)
    request_timeout: int = Field(default=300, ge=10, le=3600)


class EvaluationConfigModel(BaseModel):
    """Validated configuration for evaluation pipeline."""

    model_config = ConfigDict(validate_assignment=True)

    llm_model: str = Field(default="gpt-5.5")
    embedding_model: str = Field(default="local-tfidf")
    batch_size: int = Field(default=10, ge=1, le=100)
    enable_semantic_evaluation: bool = True
    enable_llm_judge: bool = True
    enable_retrieval_metrics: bool = True


# ============================================================================
# Helper Functions
# ============================================================================


def validate_evaluation_result(data: dict) -> None:
    """Validate an evaluation result dict for structural completeness.

    Raises ``ValueError`` if required keys are missing.
    """
    required_keys = {"original_question", "ground_truth_answer", "rag_answer"}
    missing = required_keys - set(data.keys())
    if missing:
        raise ValueError(f"Evaluation result missing keys: {missing}")
