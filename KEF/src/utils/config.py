"""
Centralized configuration for the Air Canada RAG Evaluation Framework.

All application constants, defaults, and configuration values managed through
Pydantic BaseSettings for type-safe, environment-variable-driven configuration.
"""

import logging
import os
import re
from pathlib import Path
from typing import Any, ClassVar, Optional
from urllib.parse import quote_plus

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

# Path setup for project navigation
_config_dir = Path(__file__).parent
_src_dir = _config_dir.parent
_project_root = _src_dir.parent

logger = logging.getLogger(__name__)


def secret_is_configured(value: SecretStr | str | None) -> bool:
    """Return whether a secret-like setting has a non-empty value without exposing it."""
    if value is None:
        return False
    if isinstance(value, SecretStr):
        return bool(value.get_secret_value().strip())
    return bool(str(value).strip())


class AppSettings(BaseSettings):
    """
    Application settings loaded from environment variables and .env files.

    All configuration is centralized here using Pydantic BaseSettings pattern
    to eliminate magic numbers and hardcoded values throughout the codebase.
    """

    model_config = SettingsConfigDict(
        env_file=str(_project_root / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """
        Customize the order of precedence for configuration sources.

        Priority order (highest to lowest):
        1. Init settings (arguments passed to constructor)
        2. Environment variables
        3. .env file settings (fallback for local development)
        4. File secrets
        """
        return init_settings, env_settings, dotenv_settings, file_secret_settings

    # ============================================================================
    # CORE APPLICATION SETTINGS
    # ============================================================================
    ENVIRONMENT: str = Field(default="local", alias="ENV")
    APP_NAME: str = Field(default="rag-evaluation-framework", alias="APP_NAME")
    TIMEZONE: str = Field(default="America/New_York", alias="TIMEZONE")
    DEBUG_MODE: bool = Field(default=False, alias="DEBUG_MODE")

    # ============================================================================
    # OPENAI MODEL CONFIGURATION
    # ============================================================================
    OPENAI_API_KEY: SecretStr = Field(default=SecretStr(""), alias="OPENAI_API_KEY")
    OPENAI_MODEL: str = Field(default="gpt-5.5", alias="OPENAI_MODEL")
    OPENAI_REASONING_EFFORT: str = Field(default="xhigh", alias="OPENAI_REASONING_EFFORT")
    OPENAI_MAX_OUTPUT_TOKENS: int = Field(default=4096, alias="OPENAI_MAX_OUTPUT_TOKENS")

    # SSL Certificate Configuration
    SSL_CERT_PATH: str | None = Field(default=None, alias="SSL_CERT_PATH")
    SSL_CERT_FILE: str | None = Field(default=None, alias="SSL_CERT_FILE")  # Also set as env var for libraries

    # ============================================================================
    # MODEL CONFIGURATION
    # ============================================================================
    # Default LLM Models
    DEFAULT_MODEL: str = Field(default="gpt-5.5", alias="DEFAULT_MODEL")
    DEFAULT_MODEL_NAME: str = Field(default="gpt-5.5", alias="DEFAULT_MODEL_NAME")
    FALLBACK_MODEL: str = Field(default="gpt-5.5", alias="FALLBACK_MODEL")
    DEFAULT_EMBEDDING_MODEL: str = Field(default="local-tfidf", alias="DEFAULT_EMBEDDING_MODEL")

    # Model Temperature Settings
    DEFAULT_TEMPERATURE: float = Field(default=0.7, alias="DEFAULT_TEMPERATURE")  # Between 0.0 and 2.0
    DETERMINISTIC_TEMPERATURE: ClassVar[float] = 0.0  # For deterministic outputs
    LLM_JUDGE_TEMPERATURE: float = Field(default=0.1, alias="LLM_JUDGE_TEMPERATURE")  # Low temp for consistent judging

    # Embedding Dimensions
    EMBEDDING_DIMENSION: int = Field(default=768, alias="EMBEDDING_DIMENSION")

    # ============================================================================
    # CONCURRENCY & PERFORMANCE SETTINGS
    # ============================================================================
    DEFAULT_MAX_CONCURRENCY: int = Field(default=10, alias="DEFAULT_MAX_CONCURRENCY")  # Max concurrent operations
    DEFAULT_BATCH_SIZE: int = Field(default=3, alias="DEFAULT_BATCH_SIZE")  # Default batch size for processing
    DEFAULT_PARALLEL_BATCH_SIZE: int = Field(default=3, alias="DEFAULT_PARALLEL_BATCH_SIZE")  # Parallel batch size
    DEFAULT_ENABLE_PARALLEL: bool = Field(default=True, alias="DEFAULT_ENABLE_PARALLEL")  # Enable parallel processing

    # Specific batch sizes for different operations
    SEMANTIC_EVAL_BATCH_SIZE: int = Field(default=10, alias="SEMANTIC_EVAL_BATCH_SIZE")  # Semantic similarity batching
    LLM_JUDGE_BATCH_SIZE: int = Field(default=3, alias="LLM_JUDGE_BATCH_SIZE")  # Conservative for LLM calls
    EVALUATION_BATCH_SIZE: int = Field(default=5, alias="EVALUATION_BATCH_SIZE")  # Main evaluation batch size

    # Batch delays (seconds between batches to avoid rate limiting)
    DEFAULT_BATCH_DELAY: float = Field(default=0.0, alias="DEFAULT_BATCH_DELAY")  # Delay between batches in seconds

    # ============================================================================
    # RETRY CONFIGURATION
    # ============================================================================
    DEFAULT_MAX_RETRIES: int = Field(default=3, alias="DEFAULT_MAX_RETRIES")  # Standard retry count
    DEFAULT_RETRY_DELAY: float = Field(default=1.0, alias="DEFAULT_RETRY_DELAY")  # Initial retry delay in seconds
    DEFAULT_RETRY_BACKOFF: float = Field(default=2.0, alias="DEFAULT_RETRY_BACKOFF")  # Exponential backoff multiplier

    # Specialized retry configurations
    RATE_LIMITED_MAX_RETRIES: int = Field(default=5, alias="RATE_LIMITED_MAX_RETRIES")  # More retries for rate limits
    RATE_LIMITED_INITIAL_DELAY: float = Field(default=3.0, alias="RATE_LIMITED_INITIAL_DELAY")  # Longer initial delay
    RATE_LIMITED_BACKOFF: float = Field(default=2.5, alias="RATE_LIMITED_BACKOFF")  # Steeper backoff

    FILE_IO_MAX_RETRIES: int = Field(default=2, alias="FILE_IO_MAX_RETRIES")
    FILE_IO_DELAY: float = Field(default=0.5, alias="FILE_IO_DELAY")

    BLOB_DOWNLOAD_MAX_RETRIES: int = Field(default=3, alias="BLOB_DOWNLOAD_MAX_RETRIES")
    BLOB_DOWNLOAD_DELAY: float = Field(default=2.0, alias="BLOB_DOWNLOAD_DELAY")

    # Timeout Configuration
    DEFAULT_REQUEST_TIMEOUT: int = Field(default=300, alias="DEFAULT_REQUEST_TIMEOUT")  # 5 minutes in seconds
    DEFAULT_SESSION_TIMEOUT: int = Field(default=3600, alias="DEFAULT_SESSION_TIMEOUT")  # 1 hour in seconds
    RAG_QUERY_TIMEOUT: int = Field(default=30, alias="RAG_QUERY_TIMEOUT")

    # Air Canada CHAIAgent endpoint.
    CHAI_AGENT_BASE_URL: str = Field(
        default="http://localhost:9000",
        alias="CHAI_AGENT_BASE_URL",
        description="Base URL for the Air Canada CHAIAgent RAG endpoint. POST /rag/search is used by default.",
    )
    CHAI_AGENT_ANSWER_URL: str = Field(
        default="",
        alias="CHAI_AGENT_ANSWER_URL",
        description=(
            "Optional CHAIAgent public-answer endpoint (/chat/unified or OpenAI-compatible chat). "
            "When set, evaluations use this answer for semantic and judge scoring while retaining "
            "/rag/search for retrieval metrics."
        ),
    )
    CHAI_AGENT_ANSWER_MODEL: str = Field(
        default="chai-agent",
        alias="CHAI_AGENT_ANSWER_MODEL",
        description="Model name sent to CHAIAgent's OpenAI-compatible answer endpoint.",
    )

    # Job Platform Settings
    JOB_ID: str = Field(default="", alias="JOB_ID")

    # ============================================================================
    # QUALITY THRESHOLDS
    # ============================================================================
    # Overall Quality
    MIN_QUALITY_THRESHOLD: float = Field(default=0.8, alias="MIN_QUALITY_THRESHOLD")  # Between 0.0 and 1.0
    OVERALL_QUALITY_THRESHOLD: float = Field(default=0.8, alias="OVERALL_QUALITY_THRESHOLD")  # Alias
    HIGH_QUALITY_THRESHOLD: float = Field(default=0.9, alias="HIGH_QUALITY_THRESHOLD")

    # Question Quality Thresholds
    MIN_QUESTION_CLARITY: float = Field(default=0.9, alias="MIN_QUESTION_CLARITY")  # Between 0.0 and 1.0
    MIN_QUESTION_RELEVANCE: float = Field(default=0.9, alias="MIN_QUESTION_RELEVANCE")

    # Answer Quality Thresholds
    MIN_ANSWER_QUALITY: float = Field(default=0.8, alias="MIN_ANSWER_QUALITY")
    MIN_ANSWER_ACCURACY: float = Field(default=0.8, alias="MIN_ANSWER_ACCURACY")  # Alias
    MIN_ANSWER_COMPLETENESS: float = Field(default=0.8, alias="MIN_ANSWER_COMPLETENESS")

    # Document Relevance
    MIN_DOCUMENT_RELEVANCE: float = Field(default=0.9, alias="MIN_DOCUMENT_RELEVANCE")

    # Legacy LLM judge score thresholds retained for old environment files.
    MIN_JUDGE_ACCURACY: float = Field(default=0.7, alias="MIN_JUDGE_ACCURACY")  # Between 0.0 and 1.0
    MIN_JUDGE_COMPLETENESS: float = Field(default=0.7, alias="MIN_JUDGE_COMPLETENESS")
    MIN_JUDGE_RELEVANCE: float = Field(default=0.7, alias="MIN_JUDGE_RELEVANCE")
    MIN_JUDGE_CLARITY: float = Field(default=0.7, alias="MIN_JUDGE_CLARITY")

    # Semantic Similarity
    MIN_SEMANTIC_SIMILARITY: float = Field(default=0.7, alias="MIN_SEMANTIC_SIMILARITY")  # Between 0.0 and 1.0

    # Evaluation Thresholds
    MAX_FAILURE_RATE: float = Field(default=0.1, alias="MAX_FAILURE_RATE")  # 10% acceptable failure rate (0.0 to 1.0)

    # ============================================================================
    # DOCUMENT PROCESSING CONFIGURATION
    # ============================================================================
    # Q&A Generation Settings
    DEFAULT_QUESTIONS_PER_DOCUMENT: int = Field(
        default=10, alias="DEFAULT_QUESTIONS_PER_DOCUMENT"
    )  # Questions to generate
    MAX_QUESTIONS_PER_DOCUMENT: int = Field(default=20, alias="MAX_QUESTIONS_PER_DOCUMENT")  # Upper limit
    MIN_QUESTIONS_PER_DOCUMENT: int = Field(default=3, alias="MIN_QUESTIONS_PER_DOCUMENT")  # Lower limit
    MAX_REFINEMENT_ITERATIONS: int = Field(default=2, alias="MAX_REFINEMENT_ITERATIONS")  # Refinement passes
    ENABLE_REFINEMENT: bool = Field(default=True, alias="ENABLE_REFINEMENT")  # Enable Q&A refinement
    MAX_GENERATOR_RETRIES: int = Field(default=1, alias="MAX_GENERATOR_RETRIES")  # Generator agent retries

    # Document Size Limits
    MAX_DOCUMENT_SIZE_MB: int = Field(default=50, alias="MAX_DOCUMENT_SIZE_MB")  # Max file size in MB

    @property
    def MAX_DOCUMENT_SIZE_BYTES(self) -> int:  # noqa: N802
        """Compute max document size in bytes from MAX_DOCUMENT_SIZE_MB."""
        return self.MAX_DOCUMENT_SIZE_MB * 1024 * 1024

    # Text Truncation Limits
    # Progress Reporting
    PROGRESS_UPDATE_INTERVAL: int = Field(default=10, alias="PROGRESS_UPDATE_INTERVAL")  # Every N documents

    # Refiner trigger settings
    REFINER_FORCE_TRIGGER: bool = Field(
        default=False, alias="REFINER_FORCE_TRIGGER"
    )  # Force trigger refiner for debugging

    # Data Manager Defaults
    DEFAULT_DOCUMENT_TYPE: str = Field(default="air_canada", alias="DEFAULT_DOCUMENT_TYPE")
    MIN_DOCUMENT_COUNT: int = Field(default=1, alias="MIN_DOCUMENT_COUNT")  # Minimum documents required

    # ============================================================================
    # FILE EXTENSIONS & FORMATS
    # ============================================================================
    # Document Extensions (as tuple for immutability)
    DOCUMENT_EXTENSIONS: ClassVar[tuple] = (".pdf", ".html", ".xml", ".txt", ".docx", ".json")
    SUPPORTED_DOCUMENT_FORMATS: ClassVar[list] = [".pdf", ".html", ".xml", ".htm", ".json"]  # Alias
    PDF_EXTENSIONS: ClassVar[tuple] = (".pdf",)
    TEXT_EXTENSIONS: ClassVar[tuple] = (".txt", ".md")

    # Output File Extensions
    JSON_EXTENSION: ClassVar[str] = ".json"
    CSV_EXTENSION: ClassVar[str] = ".csv"
    LOG_EXTENSION: ClassVar[str] = ".log"

    # ============================================================================
    # PLATFORM / JOB RUNNER CONFIGURATION
    # ============================================================================
    CORS_ORIGINS: list[str] = Field(
        default=["http://localhost:5173", "http://localhost:5174", "http://localhost:3000"],
        alias="CORS_ORIGINS",
        description="Allowed CORS origins",
    )
    STORAGE_BACKEND: str = Field(default="local", alias="STORAGE_BACKEND")
    DATABASE_URL: str = Field(
        default="",
        alias="DATABASE_URL",
        description="PostgreSQL connection string. Empty = auto-configure from DB_* components or local Postgres.",
    )
    DB_HOST: str = Field(default="", alias="DB_HOST", description="Database host")
    DB_PORT: str = Field(default="5432", alias="DB_PORT")
    DB_NAME: str = Field(default="", alias="DB_NAME")
    DB_USER: str = Field(default="", alias="DB_USER")
    DB_PASSWORD: str = Field(default="", alias="DB_PASSWORD")
    DB_SCHEMA: str = Field(
        default="kef",
        alias="DB_SCHEMA",
        description="PostgreSQL schema for KEF tables.",
    )
    RAG_CORPUS_DATABASE_URL: SecretStr = Field(
        default=SecretStr(""),
        alias="RAG_CORPUS_DATABASE_URL",
        description="PostgreSQL connection string for the Air Canada RAG corpus export.",
    )
    RAG_CORPUS_TABLE: str = Field(default="embeddings", alias="RAG_CORPUS_TABLE")
    JOBS_DIR: str = Field(default="jobs", alias="JOBS_DIR", description="Job state directory, relative to DATA_DIR")
    WORKER_POLL_INTERVAL: float = Field(
        default=5.0,
        alias="WORKER_POLL_INTERVAL",
        description="Seconds between worker poll cycles for pending jobs",
    )
    JOB_TIMEOUT_HOURS: int = Field(
        default=4, alias="JOB_TIMEOUT_HOURS", description="Hours before a RUNNING job is considered stale"
    )

    # API server
    API_HOST: str = Field(default="0.0.0.0", alias="API_HOST")
    API_PORT: int = Field(default=8080, alias="API_PORT")
    # URL prefix the app is mounted at. When set, middleware strips this prefix
    # before routing so local reverse-proxy setups can use a path prefix.
    APP_PATH_PREFIX: str = Field(default="", alias="APP_PATH_PREFIX")

    # Concurrency limits (per job type)
    MAX_CONCURRENT_QA_GENERATION: int = Field(default=1, alias="MAX_CONCURRENT_QA_GENERATION")
    MAX_CONCURRENT_EVALUATION: int = Field(default=1, alias="MAX_CONCURRENT_EVALUATION")

    # ============================================================================
    # PATHS & DIRECTORIES
    # ============================================================================
    # Base Directory Paths (computed dynamically in validator)
    DATA_DIR: Path = Field(default=_project_root / "data")
    LOGS_DIR: Path = Field(default=_project_root / "logs")
    DOWNLOADS_DIR: Path = Field(default=_project_root / "downloads")
    EVALUATIONS_DIR: Path = Field(default=_project_root / "evaluations")
    CERTS_DIR: Path = Field(default=_project_root / "certs")

    # Q&A generation paths (relative)
    DEFAULT_DOCUMENTS_PATH: str = Field(default="data/documents/air_canada", alias="DEFAULT_DOCUMENTS_PATH")
    DEFAULT_METADATA_PATH: str = Field(default="data/metadata/air_canada", alias="DEFAULT_METADATA_PATH")
    DEFAULT_OUTLINE_PATH: str = Field(default="data/documents/air_canada_outline.csv", alias="DEFAULT_OUTLINE_PATH")

    DEFAULT_QA_OUTPUT_PATH: str = Field(default="data/generated_qa", alias="DEFAULT_QA_OUTPUT_PATH")
    DEFAULT_LOGS_PATH: str = Field(default="logs", alias="DEFAULT_LOGS_PATH")

    # Evaluation Paths
    DEFAULT_EVAL_OUTPUT_PATH: str = Field(default="data/evaluations", alias="DEFAULT_EVAL_OUTPUT_PATH")
    DEFAULT_RAG_EVAL_OUTPUT_DIR: str = Field(default="data/rag_evaluations", alias="DEFAULT_RAG_EVAL_OUTPUT_DIR")

    # Data Manager Directory Defaults
    DATA_MANAGER_DOCUMENTS_DIR: str = Field(default="data/documents", alias="DATA_MANAGER_DOCUMENTS_DIR")
    DATA_MANAGER_METADATA_DIR: str = Field(default="data/metadata", alias="DATA_MANAGER_METADATA_DIR")

    # ============================================================================
    # LOGGING CONFIGURATION
    # ============================================================================
    DEFAULT_LOG_LEVEL: str = Field(default="INFO", alias="LOG_LEVEL")  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    DEFAULT_LOG_FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    DEFAULT_LOG_DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"
    USE_RICH_LOGGING: bool = Field(default=True, alias="USE_RICH_LOGGING")  # Use Rich formatting

    # Noisy Loggers to Suppress
    NOISY_LOGGERS: ClassVar[list] = [
        "py.warnings",
        "urllib3",
        "httpx",
        "httpcore",
    ]

    # ============================================================================
    # EVALUATION CONFIGURATION
    # ============================================================================
    # Feature Flags
    ENABLE_SEMANTIC_SIMILARITY: bool = Field(default=True, alias="ENABLE_SEMANTIC_SIMILARITY")
    ENABLE_SEMANTIC_EVALUATION: bool = Field(default=True, alias="ENABLE_SEMANTIC_EVALUATION")  # Alias
    ENABLE_LLM_JUDGE: bool = Field(default=True, alias="ENABLE_LLM_JUDGE")
    ENABLE_RETRIEVAL_METRICS: bool = Field(default=True, alias="ENABLE_RETRIEVAL_METRICS")
    ENABLE_PARALLEL_PROCESSING: bool = Field(default=True, alias="ENABLE_PARALLEL_PROCESSING")

    # LLM Judge Model Configuration
    LLM_JUDGE_MODEL: str = Field(default="gpt-5.5", alias="LLM_JUDGE_MODEL")
    LLM_JUDGE_MAX_OUTPUT_TOKENS: int = Field(default=16384, alias="LLM_JUDGE_MAX_OUTPUT_TOKENS")
    # Maximum characters of RAG answer passed to the LLM judge. Prevents runaway
    # prompts for very large raw JSON responses, but large enough that typical API
    # responses are NOT truncated (the old 2000-char limit systematically punished
    # completeness on API-sourced evaluations).
    LLM_JUDGE_MAX_ANSWER_CHARS: int = Field(default=50000, alias="LLM_JUDGE_MAX_ANSWER_CHARS")

    # Embedding Model for Semantic Similarity
    EMBEDDING_MODEL: str = Field(default="local-tfidf", alias="EMBEDDING_MODEL")

    # Active RAG composite score weights (must sum to 1.0)
    SCORE_WEIGHT_GROUNDEDNESS: float = Field(default=0.45, alias="SCORE_WEIGHT_GROUNDEDNESS")
    SCORE_WEIGHT_ANSWER_QUALITY: float = Field(default=0.40, alias="SCORE_WEIGHT_ANSWER_QUALITY")
    SCORE_WEIGHT_SOURCE_DOCUMENT_RECALL: float = Field(default=0.15, alias="SCORE_WEIGHT_SOURCE_DOCUMENT_RECALL")

    # Legacy/diagnostic score weights retained for old result compatibility.
    SCORE_WEIGHT_SEMANTIC_SIMILARITY: float = Field(default=0.20, alias="SCORE_WEIGHT_SEMANTIC_SIMILARITY")
    SCORE_WEIGHT_LLM_JUDGE_ACCURACY: float = Field(default=0.17, alias="SCORE_WEIGHT_LLM_JUDGE_ACCURACY")
    SCORE_WEIGHT_LLM_JUDGE_COMPLETENESS: float = Field(default=0.17, alias="SCORE_WEIGHT_LLM_JUDGE_COMPLETENESS")
    SCORE_WEIGHT_LLM_JUDGE_RELEVANCE: float = Field(default=0.17, alias="SCORE_WEIGHT_LLM_JUDGE_RELEVANCE")
    SCORE_WEIGHT_LLM_JUDGE_CLARITY: float = Field(default=0.14, alias="SCORE_WEIGHT_LLM_JUDGE_CLARITY")

    # Retrieval Metrics K-Values
    RETRIEVAL_K_VALUES: ClassVar[list] = [1, 3, 5, 10]  # For precision@k, recall@k

    # ============================================================================
    # VALIDATION RULES & CONSTANTS
    # ============================================================================
    # Document ID validation
    DOCUMENT_ID_MIN_LENGTH: ClassVar[int] = 1

    # Score Ranges
    SCORE_MIN: ClassVar[float] = 0.0
    SCORE_MAX: ClassVar[float] = 1.0

    # ============================================================================
    # VALIDATORS
    # ============================================================================

    @model_validator(mode="after")
    def set_dynamic_paths_and_load_secrets(self) -> "AppSettings":
        """
        Set dynamic paths.
        Runs after all fields are loaded from environment.

        Side effects (directory creation, SSL config) are deferred to
        initialize() so that importing this module stays side-effect-free.
        """
        # Auto-configure DATABASE_URL if not set
        if not self.DATABASE_URL:
            if self.DB_HOST:
                user = quote_plus(self.DB_USER or "postgres")
                password = quote_plus(self.DB_PASSWORD or "postgres")
                db_name = self.DB_NAME or "kef"
                port = self.DB_PORT or "5432"
                self.DATABASE_URL = f"postgresql+asyncpg://{user}:{password}@{self.DB_HOST}:{port}/{db_name}"
                logger.info("Built DATABASE_URL from DB_* components (host=%s, db=%s)", self.DB_HOST, db_name)
            else:
                # Local development fallback
                self.DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/kef"
                logger.info("Using local fallback DATABASE_URL (host=localhost)")

        return self

    def initialize(self) -> None:
        """Perform side effects: create directories, configure SSL.

        Call once at application startup (API server lifespan or job runner main).
        Safe to call multiple times — subsequent calls are no-ops.
        """
        if getattr(self, "_initialized", False):
            return
        self._ensure_directories()
        self.configure_ssl_certs()
        object.__setattr__(self, "_initialized", True)

    def configure_ssl_certs(self) -> None:
        """Configure SSL certificate paths for enterprise CA trust chain.

        Resolution order:
        1. Explicit SSL_CERT_PATH from .env or environment — use as-is.
        2. SSL_CERT_FILE already set by the environment — adopt it.
        3. Fall back to enterprise root CA cert.
        """
        if self.ENVIRONMENT != "test":
            logger.info("Configuring SSL certificates")

        if not self.SSL_CERT_PATH:
            # Check if SSL_CERT_FILE was pre-set and points to a real file.
            existing_cert_file = os.environ.get("SSL_CERT_FILE")
            if existing_cert_file and Path(existing_cert_file).exists():
                self.SSL_CERT_PATH = existing_cert_file
                logger.info(f"Using existing SSL_CERT_FILE from environment: {existing_cert_file}")
            else:
                self.SSL_CERT_PATH = None

        # Propagate to all SSL env vars used by various libraries
        if self.SSL_CERT_PATH:
            for var in ("SSL_CERT_PATH", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
                os.environ[var] = self.SSL_CERT_PATH
                logger.info(f"Set {var}: {self.SSL_CERT_PATH}")

    @field_validator(
        "MAX_FAILURE_RATE",
        "MIN_QUALITY_THRESHOLD",
        "OVERALL_QUALITY_THRESHOLD",
        "HIGH_QUALITY_THRESHOLD",
        "MIN_QUESTION_CLARITY",
        "MIN_QUESTION_RELEVANCE",
        "MIN_ANSWER_QUALITY",
        "MIN_ANSWER_ACCURACY",
        "MIN_ANSWER_COMPLETENESS",
        "MIN_DOCUMENT_RELEVANCE",
        "MIN_JUDGE_ACCURACY",
        "MIN_JUDGE_COMPLETENESS",
        "MIN_JUDGE_RELEVANCE",
        "MIN_JUDGE_CLARITY",
        "MIN_SEMANTIC_SIMILARITY",
    )
    @classmethod
    def validate_threshold_range(cls, v: float) -> float:
        """Validate that threshold values are between 0.0 and 1.0."""
        if not (0.0 <= v <= 1.0):
            raise ValueError(f"Threshold must be between 0.0 and 1.0, got {v}")
        return v

    @field_validator(
        "SCORE_WEIGHT_GROUNDEDNESS",
        "SCORE_WEIGHT_ANSWER_QUALITY",
        "SCORE_WEIGHT_SOURCE_DOCUMENT_RECALL",
        "SCORE_WEIGHT_SEMANTIC_SIMILARITY",
        "SCORE_WEIGHT_LLM_JUDGE_ACCURACY",
        "SCORE_WEIGHT_LLM_JUDGE_COMPLETENESS",
        "SCORE_WEIGHT_LLM_JUDGE_RELEVANCE",
        "SCORE_WEIGHT_LLM_JUDGE_CLARITY",
    )
    @classmethod
    def validate_weight_range(cls, v: float) -> float:
        """Validate that score weights are between 0.0 and 1.0."""
        if not (0.0 <= v <= 1.0):
            raise ValueError(f"Score weight must be between 0.0 and 1.0, got {v}")
        return v

    @field_validator(
        "DEFAULT_TEMPERATURE",
        "LLM_JUDGE_TEMPERATURE",
    )
    @classmethod
    def validate_temperature_range(cls, v: float) -> float:
        """Validate that temperature values are between 0.0 and 2.0."""
        if not (0.0 <= v <= 2.0):
            raise ValueError(f"Temperature must be between 0.0 and 2.0, got {v}")
        return v

    # Composite weight groups validated by validate_score_weights_sum.
    # Each entry: (group_label, attr_names, on_zero) where on_zero is
    # "equal" (assign equal weights) or "raise" (raise ValueError).
    _COMPOSITE_WEIGHT_GROUPS: ClassVar[list[tuple[str, tuple[str, ...], str]]] = [
        (
            "RAG composite",
            (
                "SCORE_WEIGHT_GROUNDEDNESS",
                "SCORE_WEIGHT_ANSWER_QUALITY",
                "SCORE_WEIGHT_SOURCE_DOCUMENT_RECALL",
            ),
            "equal",
        ),
    ]

    def _validate_weight_group(self, label: str, attrs: tuple[str, ...], on_zero: str) -> None:
        """Validate & normalize a single composite weight group in place.

        Args:
            label: Human-readable group name used in log messages.
            attrs: Tuple of attribute names whose values sum to the group total.
            on_zero: "equal" to fall back to equal weights, "raise" to reject.
        """
        total_weight = sum(getattr(self, attr) for attr in attrs)

        if total_weight == 0:
            if on_zero == "raise":
                raise ValueError(f"All {label} score weights are zero; at least one weight must be positive.")
            logger.warning(f"All {label} score weights are zero. Assigning equal weights.")
            equal_weight = 1.0 / len(attrs)
            for attr in attrs:
                setattr(self, attr, equal_weight)
            return

        # Allow small floating point error
        if not (0.99 <= total_weight <= 1.01):
            logger.warning(f"{label} score weights sum to {total_weight:.4f}, expected 1.0. Normalizing weights.")
            for attr in attrs:
                setattr(self, attr, getattr(self, attr) / total_weight)

    @model_validator(mode="after")
    def validate_score_weights_sum(self) -> "AppSettings":
        """Validate that all composite score weight groups sum to 1.0.

        Covers the RAG composite weights. The group is checked and normalized
        in place when its sum deviates from 1.0.
        """
        logger.info("Validating composite score weight groups sum to 1.0.")
        for label, attrs, on_zero in self._COMPOSITE_WEIGHT_GROUPS:
            self._validate_weight_group(label, attrs, on_zero)
        return self

    # ============================================================================
    # HELPER METHODS
    # ============================================================================

    def _ensure_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        for directory in [self.DATA_DIR, self.LOGS_DIR, self.DOWNLOADS_DIR, self.EVALUATIONS_DIR]:
            directory.mkdir(parents=True, exist_ok=True)

    def get_default_score_weights(self) -> dict[str, float]:
        """Get composite score weights as a dictionary."""
        return {
            "groundedness_normalized": self.SCORE_WEIGHT_GROUNDEDNESS,
            "answer_quality_normalized": self.SCORE_WEIGHT_ANSWER_QUALITY,
            "source_document_recall": self.SCORE_WEIGHT_SOURCE_DOCUMENT_RECALL,
        }

    def validate_score(self, score: float) -> bool:
        """Check if a score is within valid range [0.0, 1.0]."""
        return self.SCORE_MIN <= score <= self.SCORE_MAX

    def validate_chronicle_id(self, chronicle_id: str) -> bool:
        """Backward-compatible document ID validation."""
        return len(str(chronicle_id).strip()) >= self.DOCUMENT_ID_MIN_LENGTH

    def get_config_dict(self) -> dict:
        """Get a dictionary of key configuration values for display/logging."""
        return {
            "environment": self.ENVIRONMENT,
            "model": self.DEFAULT_MODEL,
            "embedding_model": self.DEFAULT_EMBEDDING_MODEL,
            "max_concurrency": self.DEFAULT_MAX_CONCURRENCY,
            "batch_size": self.DEFAULT_BATCH_SIZE,
            "questions_per_document": self.DEFAULT_QUESTIONS_PER_DOCUMENT,
            "quality_threshold": self.MIN_QUALITY_THRESHOLD,
            "max_retries": self.DEFAULT_MAX_RETRIES,
            "request_timeout": self.DEFAULT_REQUEST_TIMEOUT,
            "enable_parallel": self.DEFAULT_ENABLE_PARALLEL,
        }

    _SNAPSHOT_SECRET_PATTERN: ClassVar[re.Pattern[str]] = re.compile(r"(password|secret|key|token)", re.IGNORECASE)

    def get_config_snapshot(self) -> dict[str, Any]:
        """Return a redacted snapshot of evaluation-relevant settings.

        Stored on each batch evaluation result so a run is reproducible
        from the persisted record alone. Any field whose name matches
        ``(password|secret|key|token)`` is dropped, and ``SecretStr``
        values are never read. The snapshot is intentionally narrow:
        only fields that influence judge scoring or composite weighting.
        """
        keys = (
            "LLM_JUDGE_MODEL",
            "LLM_JUDGE_TEMPERATURE",
            "LLM_JUDGE_MAX_OUTPUT_TOKENS",
            "LLM_JUDGE_MAX_ANSWER_CHARS",
            "OPENAI_MODEL",
            "OPENAI_REASONING_EFFORT",
            "OPENAI_MAX_OUTPUT_TOKENS",
            "EMBEDDING_MODEL",
            "SCORE_WEIGHT_GROUNDEDNESS",
            "SCORE_WEIGHT_ANSWER_QUALITY",
            "SCORE_WEIGHT_SOURCE_DOCUMENT_RECALL",
        )
        snapshot: dict[str, Any] = {}
        for key in keys:
            if self._SNAPSHOT_SECRET_PATTERN.search(key):
                continue
            value = getattr(self, key, None)
            if isinstance(value, SecretStr):
                continue
            snapshot[key] = value
        return snapshot


# ============================================================================
# SINGLETON INSTANCE
# ============================================================================

# Create global settings instance (singleton pattern)
settings = AppSettings()

# Log configuration on import (only in non-test environments)
if settings.ENVIRONMENT != "test":
    logger.info(f"Configuration loaded for environment: {settings.ENVIRONMENT}")
    logger.debug(f"Project root: {_project_root}")


# ============================================================================
# BACKWARD COMPATIBILITY EXPORTS (Deprecated - use settings.FIELD_NAME instead)
# ============================================================================

# These are provided for backward compatibility during migration
# New code should use: from utils.config import settings; settings.FIELD_NAME

# Model Configuration
DEFAULT_MODEL = settings.DEFAULT_MODEL
DEFAULT_MODEL_NAME = settings.DEFAULT_MODEL_NAME
FALLBACK_MODEL = settings.FALLBACK_MODEL
DEFAULT_EMBEDDING_MODEL = settings.DEFAULT_EMBEDDING_MODEL
DEFAULT_TEMPERATURE = settings.DEFAULT_TEMPERATURE
DETERMINISTIC_TEMPERATURE = settings.DETERMINISTIC_TEMPERATURE

# Concurrency & Performance
DEFAULT_MAX_CONCURRENCY = settings.DEFAULT_MAX_CONCURRENCY
DEFAULT_BATCH_SIZE = settings.DEFAULT_BATCH_SIZE
DEFAULT_PARALLEL_BATCH_SIZE = settings.DEFAULT_PARALLEL_BATCH_SIZE
DEFAULT_ENABLE_PARALLEL = settings.DEFAULT_ENABLE_PARALLEL

# Retry Configuration
DEFAULT_MAX_RETRIES = settings.DEFAULT_MAX_RETRIES
DEFAULT_RETRY_DELAY = settings.DEFAULT_RETRY_DELAY
DEFAULT_RETRY_BACKOFF = settings.DEFAULT_RETRY_BACKOFF
DEFAULT_REQUEST_TIMEOUT = settings.DEFAULT_REQUEST_TIMEOUT
DEFAULT_SESSION_TIMEOUT = settings.DEFAULT_SESSION_TIMEOUT

# Quality Thresholds
MIN_QUALITY_THRESHOLD = settings.MIN_QUALITY_THRESHOLD
OVERALL_QUALITY_THRESHOLD = settings.OVERALL_QUALITY_THRESHOLD
HIGH_QUALITY_THRESHOLD = settings.HIGH_QUALITY_THRESHOLD
MIN_QUESTION_CLARITY = settings.MIN_QUESTION_CLARITY
MIN_QUESTION_RELEVANCE = settings.MIN_QUESTION_RELEVANCE
MIN_ANSWER_QUALITY = settings.MIN_ANSWER_QUALITY
MIN_ANSWER_ACCURACY = settings.MIN_ANSWER_ACCURACY
MIN_ANSWER_COMPLETENESS = settings.MIN_ANSWER_COMPLETENESS
MIN_DOCUMENT_RELEVANCE = settings.MIN_DOCUMENT_RELEVANCE
MIN_JUDGE_ACCURACY = settings.MIN_JUDGE_ACCURACY
MIN_JUDGE_COMPLETENESS = settings.MIN_JUDGE_COMPLETENESS
MIN_JUDGE_RELEVANCE = settings.MIN_JUDGE_RELEVANCE
MIN_JUDGE_CLARITY = settings.MIN_JUDGE_CLARITY
MIN_SEMANTIC_SIMILARITY = settings.MIN_SEMANTIC_SIMILARITY
MAX_FAILURE_RATE = settings.MAX_FAILURE_RATE

# Document Processing
DEFAULT_QUESTIONS_PER_DOCUMENT = settings.DEFAULT_QUESTIONS_PER_DOCUMENT
MAX_QUESTIONS_PER_DOCUMENT = settings.MAX_QUESTIONS_PER_DOCUMENT
MIN_QUESTIONS_PER_DOCUMENT = settings.MIN_QUESTIONS_PER_DOCUMENT
MAX_REFINEMENT_ITERATIONS = settings.MAX_REFINEMENT_ITERATIONS
ENABLE_REFINEMENT = settings.ENABLE_REFINEMENT
DOCUMENT_EXTENSIONS = settings.DOCUMENT_EXTENSIONS
SUPPORTED_DOCUMENT_FORMATS = settings.SUPPORTED_DOCUMENT_FORMATS
PDF_EXTENSIONS = settings.PDF_EXTENSIONS
TEXT_EXTENSIONS = settings.TEXT_EXTENSIONS
JSON_EXTENSION = settings.JSON_EXTENSION
CSV_EXTENSION = settings.CSV_EXTENSION
LOG_EXTENSION = settings.LOG_EXTENSION

# Paths & Directories
DATA_DIR = settings.DATA_DIR
LOGS_DIR = settings.LOGS_DIR
DOWNLOADS_DIR = settings.DOWNLOADS_DIR
EVALUATIONS_DIR = settings.EVALUATIONS_DIR
DEFAULT_DOCUMENTS_PATH = settings.DEFAULT_DOCUMENTS_PATH
DEFAULT_METADATA_PATH = settings.DEFAULT_METADATA_PATH
DEFAULT_QA_OUTPUT_PATH = settings.DEFAULT_QA_OUTPUT_PATH
DEFAULT_LOGS_PATH = settings.DEFAULT_LOGS_PATH
DEFAULT_EVAL_OUTPUT_PATH = settings.DEFAULT_EVAL_OUTPUT_PATH

# Logging Configuration
DEFAULT_LOG_LEVEL = settings.DEFAULT_LOG_LEVEL
DEFAULT_LOG_FORMAT = settings.DEFAULT_LOG_FORMAT
DEFAULT_LOG_DATE_FORMAT = settings.DEFAULT_LOG_DATE_FORMAT
NOISY_LOGGERS = settings.NOISY_LOGGERS

# Evaluation Configuration
ENABLE_SEMANTIC_SIMILARITY = settings.ENABLE_SEMANTIC_SIMILARITY
ENABLE_SEMANTIC_EVALUATION = settings.ENABLE_SEMANTIC_EVALUATION
ENABLE_LLM_JUDGE = settings.ENABLE_LLM_JUDGE
ENABLE_RETRIEVAL_METRICS = settings.ENABLE_RETRIEVAL_METRICS
ENABLE_PARALLEL_PROCESSING = settings.ENABLE_PARALLEL_PROCESSING
LLM_JUDGE_MODEL = settings.LLM_JUDGE_MODEL
LLM_JUDGE_TEMPERATURE = settings.LLM_JUDGE_TEMPERATURE
EMBEDDING_MODEL = settings.EMBEDDING_MODEL
DEFAULT_SCORE_WEIGHTS = settings.get_default_score_weights()
DEFAULT_K_VALUES = settings.RETRIEVAL_K_VALUES

RAG_QUERY_TIMEOUT = settings.RAG_QUERY_TIMEOUT
CHAI_AGENT_BASE_URL = settings.CHAI_AGENT_BASE_URL
CHAI_AGENT_ANSWER_URL = settings.CHAI_AGENT_ANSWER_URL
CHAI_AGENT_ANSWER_MODEL = settings.CHAI_AGENT_ANSWER_MODEL

# Validation Rules
DOCUMENT_ID_MIN_LENGTH = settings.DOCUMENT_ID_MIN_LENGTH
SCORE_MIN = settings.SCORE_MIN
SCORE_MAX = settings.SCORE_MAX
MAX_DOCUMENT_SIZE_MB = settings.MAX_DOCUMENT_SIZE_MB
MAX_DOCUMENT_SIZE_BYTES = settings.MAX_DOCUMENT_SIZE_BYTES

# SSL_CERT_PATH is served dynamically via __getattr__ to stay in sync across module aliases

# Project root for backward compatibility
project_root = _project_root


# ============================================================================
# DYNAMIC MODULE ATTRIBUTES
# ============================================================================


def __getattr__(name: str) -> Any:
    """Serve SSL_CERT_PATH dynamically so it stays in sync across module aliases."""
    if name == "SSL_CERT_PATH":
        return os.environ.get("SSL_CERT_PATH") or settings.SSL_CERT_PATH
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# ============================================================================
# HELPER FUNCTIONS (Backward Compatibility)
# ============================================================================


def validate_score(score: float) -> bool:
    """Check if a score is within valid range."""
    return settings.validate_score(score)


def validate_chronicle_id(chronicle_id: str) -> bool:
    """Backward-compatible document ID validation."""
    return settings.validate_chronicle_id(chronicle_id)


def get_default_config_dict() -> dict:
    """Get a dictionary of all default configuration values."""
    return settings.get_config_dict()


def ensure_directories():
    """Create necessary directories if they don't exist."""
    settings._ensure_directories()
