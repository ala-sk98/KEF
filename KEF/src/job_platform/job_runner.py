"""Job runner that executes pipeline jobs.

Wraps existing Q&A generation and evaluation orchestrators
and manages job lifecycle: status updates, progress tracking, cancellation handling.
Runs inside the API process via the embedded worker loop.
"""

import asyncio
import contextvars
import json
import logging
import os
import signal
import traceback
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from typing import Any

import asyncpg
from pydantic import SecretStr

from src.job_platform.models import JobState, JobStatus, JobType
from src.job_platform.storage import StorageBackend

logger = logging.getLogger(__name__)

# Per-task job tag used by log filters to avoid cross-job contamination
# when multiple jobs run concurrently in the same process.
_ACTIVE_JOB_TAG: contextvars.ContextVar[str | None] = contextvars.ContextVar("active_job_tag", default=None)


def _optional_bool(value: Any) -> bool | None:
    """Normalize optional boolean job params from JSON or query-like inputs."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _secret_value(value: SecretStr | str | None) -> str:
    """Return a plain string for optional SecretStr settings without logging it."""
    if value is None:
        return ""
    if isinstance(value, SecretStr):
        return value.get_secret_value()
    return str(value)


class _JobContextFilter(logging.Filter):
    """Injects job_id into every log record while a job is executing.

    This makes it easy to filter API logs by job ID.
    """

    def __init__(self, job_id: str) -> None:
        """Store the short job ID prefix used for tagging."""
        super().__init__()
        self._tag = f"[{job_id[:8]}]"

    def filter(self, record: logging.LogRecord) -> bool:
        """Prepend job tag only for records emitted in this job's context."""
        active_tag = _ACTIVE_JOB_TAG.get()
        if active_tag != self._tag:
            return True

        # The same LogRecord can pass through multiple handlers. Ensure we tag once.
        if getattr(record, "_job_tagged", False):
            return True

        record.msg = f"{self._tag} {record.msg}"
        record._job_tagged = True
        return True


class _LogCapture(logging.Handler):
    """Captures log records to an in-memory buffer during job execution."""

    def __init__(self) -> None:
        """Initialize handler with a DEBUG threshold and timestamp formatter."""
        super().__init__(logging.DEBUG)
        self._buf = StringIO()
        self.setFormatter(logging.Formatter("%(levelname)-8s [%(asctime)s] %(name)s: %(message)s"))

    def emit(self, record: logging.LogRecord) -> None:
        """Write formatted record to the buffer."""
        try:
            self._buf.write(self.format(record) + "\n")
        except Exception:
            self.handleError(record)

    def get_logs(self) -> str:
        """Return all captured log lines."""
        return self._buf.getvalue()


class JobRunner:
    """Executes a single pipeline job, managing lifecycle and graceful shutdown."""

    def __init__(
        self,
        job_id: str,
        job_type: str,
        params: dict[str, Any],
        storage: StorageBackend,
        db_pool: asyncpg.Pool | None = None,
        register_signals: bool = False,
    ):
        """Initialize the job runner.

        Args:
            job_id: UUID of the job to execute.
            job_type: One of qa_generation or evaluation.
            params: Job-type-specific parameters.
            storage: Storage backend for reading/writing job state.
            db_pool: Optional asyncpg connection pool for database persistence.
            register_signals: If True, register SIGTERM/SIGINT handlers.
                Set to False when running inside the API process to avoid
                clobbering Uvicorn's signal handling.
        """
        self.job_id = job_id
        self.job_type = JobType(job_type)
        self.params = params
        self.storage = storage
        self.db_pool = db_pool
        self._shutting_down = False
        self._register_signals = register_signals
        self._cancelled_in_db = False
        self._cancel_monitor_task: asyncio.Task | None = None

    def is_cancelled(self) -> bool:
        """Return cached cancellation state — never blocks the event loop.

        The actual DB check runs in ``_cancellation_monitor`` as a background
        asyncio task, refreshing ``_cancelled_in_db`` every second via asyncpg.
        This method is safe to call from both sync orchestrator callbacks and
        async code without stalling FastAPI request handling.
        """
        if self.db_pool is None:
            try:
                state = JobState.model_validate(self.storage.read_json(f"jobs/{self.job_id}.json"))
                if state.status == JobStatus.CANCELLED:
                    self._shutting_down = True
            except Exception:
                pass
        return self._shutting_down or self._cancelled_in_db

    async def _cancellation_monitor(self, interval: float = 2.0) -> None:
        """Background asyncio task: poll DB for cancellation and write heartbeat.

        Uses the shared asyncpg pool so no thread or blocking connect is needed.
        Runs until cancelled by the ``run()`` finally block.

        Heartbeat is written every ``_HEARTBEAT_INTERVAL`` seconds so that
        startup reconciliation can distinguish genuinely orphaned jobs (no
        recent heartbeat) from jobs still actively running.
        """
        if self.db_pool is None:
            return
        from src.utils.config import settings

        schema = settings.DB_SCHEMA
        _HEARTBEAT_INTERVAL = 30.0
        _ticks_per_heartbeat = max(1, int(_HEARTBEAT_INTERVAL / interval))
        _tick = 0
        while True:
            await asyncio.sleep(interval)
            _tick += 1
            try:
                async with self.db_pool.acquire() as conn:
                    row = await conn.fetchrow(
                        f'SELECT status FROM "{schema}"."jobs" WHERE job_id=$1',
                        self.job_id,
                    )
                    if row and row["status"] == JobStatus.CANCELLED.value:
                        self._cancelled_in_db = True
                        self._shutting_down = True
                    # Write heartbeat periodically so reconciliation knows we're alive.
                    if _tick % _ticks_per_heartbeat == 0:
                        from src.db.repository import JobRepository

                        repo = JobRepository(conn)
                        await repo.update_heartbeat(self.job_id)
            except Exception:
                pass

    async def run(self) -> None:
        """Execute the job, capture all logs, then persist them to the DB on completion."""
        log_capture = _LogCapture()
        job_filter = _JobContextFilter(self.job_id)
        job_tag_token = _ACTIVE_JOB_TAG.set(job_filter._tag)
        root_logger = logging.getLogger()
        # Add job_filter to every existing root handler so that records propagated
        # from child loggers (e.g. qa_evaluation_pipeline) also get
        # tagged. Filters on the Logger itself are NOT invoked during propagation
        # (callHandlers walks handlers directly), so handler-level filters are needed.
        _tagged_handlers = list(root_logger.handlers)
        for _h in _tagged_handlers:
            _h.addFilter(job_filter)
        root_logger.addHandler(log_capture)
        log_capture.addFilter(job_filter)
        _terminal_status: JobStatus | None = None
        _terminal_error: str | None = None
        self._cancel_monitor_task = asyncio.create_task(
            self._cancellation_monitor(), name=f"cancel-monitor-{self.job_id[:8]}"
        )
        try:
            if self._register_signals:
                self._register_signal_handlers()
            await self._update_status(JobStatus.RUNNING)
            logger.info(f"Job {self.job_id} ({self.job_type}) started")

            try:
                result = await self._dispatch()
                if self.is_cancelled():
                    _terminal_status = JobStatus.CANCELLED
                    await self._update_status(JobStatus.CANCELLED, result=result, logs=log_capture.get_logs())
                    logger.info(f"Job {self.job_id} cancelled")
                else:
                    _terminal_status = JobStatus.COMPLETED
                    await self._update_status(JobStatus.COMPLETED, result=result, logs=log_capture.get_logs())
                    logger.info(f"Job {self.job_id} completed successfully")
            except (Exception, BaseExceptionGroup) as e:
                _terminal_status = JobStatus.FAILED
                _terminal_error = f"{type(e).__name__}: {e}\n{traceback.format_exc()}"
                await self._update_status(JobStatus.FAILED, error=_terminal_error, logs=log_capture.get_logs())
                logger.error(f"Job {self.job_id} failed: {e}")
        finally:
            _ACTIVE_JOB_TAG.reset(job_tag_token)
            if self._cancel_monitor_task is not None:
                self._cancel_monitor_task.cancel()
                try:
                    await self._cancel_monitor_task
                except asyncio.CancelledError:
                    pass
            root_logger.removeHandler(log_capture)
            for _h in _tagged_handlers:
                _h.removeFilter(job_filter)
            # Safety net: if any async status write failed, use sync SQL to guarantee
            # the job never stays permanently stuck in 'running'.
            if _terminal_status is not None:
                self._ensure_terminal_status_sync(_terminal_status, _terminal_error)

    def _register_signal_handlers(self) -> None:
        """Register SIGTERM handler for graceful shutdown."""
        signal.signal(signal.SIGTERM, self._handle_sigterm)
        signal.signal(signal.SIGINT, self._handle_sigterm)

    def _handle_sigterm(self, signum: int, frame: Any) -> None:
        """Set shutdown flag on SIGTERM/SIGINT."""
        logger.warning(f"Received signal {signum}, initiating graceful shutdown")
        self._shutting_down = True

    def _cancelled_result(self) -> dict[str, Any]:
        """Return a standard cancellation result dict."""
        return {"cancelled": True, "status": "cancelled", "reason": "SIGTERM received before start"}

    async def _dispatch(self) -> dict[str, Any]:
        """Route to the correct orchestrator based on job_type."""
        match self.job_type:
            case JobType.QA_GENERATION:
                return await self._run_qa_generation()
            case JobType.EVALUATION:
                return await self._run_evaluation()
            case _:
                raise ValueError(f"Unknown job type: {self.job_type}")

    async def _run_qa_generation(self) -> dict[str, Any]:
        """Run the OpenAI multi-document Q&A generation pipeline."""
        if self.is_cancelled():
            return self._cancelled_result()

        from qa_generation.openai_multi_doc_generator import OpenAIMultiDocumentQAGenerator
        from utils.config import settings

        doc_type = self.params.get("doc_type", "air_canada")
        corpus_source = str(self.params.get("corpus_source", "local_documents"))
        if corpus_source not in {"local_documents", "postgres"}:
            raise RuntimeError("corpus_source must be one of: local_documents, postgres")
        documents_path = self.params.get("documents_path")
        if not documents_path:
            documents_path = (
                f"corpus_exports/{doc_type}/{self.job_id}"
                if corpus_source == "postgres"
                else f"documents/{doc_type}"
            )
        if documents_path and not documents_path.startswith("data/") and not os.path.isabs(documents_path):
            documents_path = f"data/{documents_path}"
        questions_per_doc = self.params.get("questions_per_doc", settings.DEFAULT_QUESTIONS_PER_DOCUMENT)
        model = self.params.get("model") or settings.OPENAI_MODEL
        max_files = self.params.get("max_files")
        max_groups = self.params.get("max_groups") or 25
        dataset_id = self.params.get("dataset_id")
        dry_run = self.params.get("dry_run", False)

        await self._update_progress(0.05, "Configuring Q&A generation")
        config = {
            "provider": "openai",
            "model_name": model,
            "reasoning_effort": settings.OPENAI_REASONING_EFFORT,
            "questions_per_group": questions_per_doc,
            "doc_type": doc_type,
            "corpus_source": corpus_source,
            "documents_path": documents_path,
            "dataset_source": "agent_generated",
            "dataset_id": dataset_id,
            "max_files": max_files,
            "max_groups": max_groups,
        }

        if dry_run:
            await self._update_progress(1.0, "Dry run complete")
            return {"status": "dry_run", "documents_path": documents_path, "config": config}

        corpus_export: dict[str, Any] | None = None

        if corpus_source == "postgres":
            from qa_generation.postgres_corpus import export_documents_to_directory, load_documents_from_postgres

            dsn = _secret_value(settings.RAG_CORPUS_DATABASE_URL)
            if not dsn:
                raise RuntimeError("RAG_CORPUS_DATABASE_URL must be set for Postgres corpus Q&A generation.")

            corpus_table = str(self.params.get("corpus_table") or settings.RAG_CORPUS_TABLE)
            await self._update_progress(0.1, "Exporting Postgres corpus")
            corpus_documents = await load_documents_from_postgres(
                dsn,
                table=corpus_table,
                max_documents=max_files,
            )
            manifest = export_documents_to_directory(corpus_documents, documents_path)
            corpus_export = {
                "source": "postgres",
                "table": corpus_table,
                "documents_path": documents_path,
                "document_count": len(manifest),
            }

        await self._update_progress(0.12, "Starting Q&A generation")

        async def _qa_progress_callback(processed: int, total: int, failed: int) -> None:
            """Publish incremental QA progress so running jobs are observable in UI logs."""
            if total <= 0:
                return

            # Keep generation work in the 0.10 - 0.90 range to reserve tail room
            # for artifact upload and completion updates.
            pct = min(max(processed / total, 0.0), 1.0)
            progress = 0.1 + (0.8 * pct)
            successful = max(processed - failed, 0)
            await self._update_progress(
                progress,
                f"Generated Q&A for {processed}/{total} document groups (success: {successful}, failed: {failed})",
            )

        generator = OpenAIMultiDocumentQAGenerator(
            storage=self.storage,
            model_name=model,
            doc_type=doc_type,
            questions_per_group=questions_per_doc,
            dataset_id=dataset_id,
            max_groups=max_groups,
        )
        result = await generator.generate(
            documents_path=documents_path,
            max_files=max_files,
            progress_callback=_qa_progress_callback,
        )
        if corpus_export is not None:
            result["corpus_export"] = corpus_export

        stats = result.get("statistics") or {}
        if stats.get("successful_groups", 0) == 0 and stats.get("total_groups", 0) > 0:
            raise RuntimeError(
                f"Q&A generation failed for all {stats['total_groups']} document groups. "
                f"Check document format and API connectivity."
            )
        if result.get("question_count", 0) == 0:
            if stats.get("total_documents", 0) < 2:
                raise RuntimeError("Q&A generation requires at least two supported documents.")
            if stats.get("total_groups", 0) == 0:
                raise RuntimeError("Q&A generation did not find any multi-document groups.")
            raise RuntimeError("Q&A generation produced no verified multi-document questions.")

        await self._update_progress(1.0, "Q&A generation complete")
        return result

    async def _run_evaluation(self) -> dict[str, Any]:
        """Run the evaluation pipeline."""
        # Route to rejudge-only mode when requested
        if self.params.get("reprocess_mode") == "rejudge":
            return await self._run_rejudge()

        from qa_evaluation_pipeline.datasets import dataset_storage_path
        from qa_evaluation_pipeline.evaluation_orchestrator import EvaluationOrchestrator
        from qa_evaluation_pipeline.llm_judge import get_default_judge_model
        from utils.config import settings

        doc_type = self.params.get("doc_type", "")
        if self.params.get("dataset_source") and self.params.get("dataset_id"):
            qa_data_dir = dataset_storage_path(str(self.params["dataset_source"]), str(self.params["dataset_id"]))
            doc_type = doc_type or "air_canada"
        else:
            default_qa_path = f"generated_qa/{doc_type}" if doc_type else "generated_qa"
            qa_data_dir = self.params.get("qa_data_path", default_qa_path)

        # qa_data_dir may be a DATA_DIR-relative prefix such as
        # "generated_qa/air_canada" or "evaluation_sets/manual_curated/foo.json".
        # The evaluator consumes filesystem paths.
        if not qa_data_dir.startswith("/"):
            qa_data_dir = str(settings.DATA_DIR / qa_data_dir)
        rag_endpoint = self.params.get("rag_endpoint") or getattr(
            settings,
            "CHAI_AGENT_BASE_URL",
            "http://localhost:9000",
        )
        evaluation_model = self.params.get("evaluation_model", get_default_judge_model())
        embedding_model = self.params.get("embedding_model", settings.DEFAULT_EMBEDDING_MODEL)
        output_dir = self.params.get("output_dir", settings.DEFAULT_RAG_EVAL_OUTPUT_DIR)
        batch_size = self.params.get("batch_size", settings.EVALUATION_BATCH_SIZE)
        batch_delay = self.params.get("batch_delay", settings.DEFAULT_BATCH_DELAY)
        max_files = self.params.get("max_files")
        max_questions = self.params.get("max_questions")
        question_ids = self.params.get("question_ids")
        source_eval_run_id = self.params.get("source_eval_run_id")
        enable_semantic_evaluation = self.params.get("enable_semantic_evaluation")
        enable_llm_judge = self.params.get("enable_llm_judge")
        enable_retrieval_metrics = self.params.get("enable_retrieval_metrics")

        evaluation_name = self.params.get("evaluation_name", "")
        name_tag = f"{evaluation_name}_" if evaluation_name else ""
        run_id = f"eval_{name_tag}{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}"

        await self._update_progress(0.05, "Configuring evaluation pipeline")

        orchestrator = EvaluationOrchestrator(
            rag_endpoint=rag_endpoint,
            model_name=evaluation_model,
            embedding_model=embedding_model,
            output_dir=output_dir,
            progress_callback=self._update_progress,
            cancellation_check=self.is_cancelled,
            run_id=run_id,
            evaluation_mode="rag",
            doc_type=doc_type,
            enable_semantic_evaluation=_optional_bool(enable_semantic_evaluation),
            enable_llm_judge=_optional_bool(enable_llm_judge),
            enable_retrieval_metrics=_optional_bool(enable_retrieval_metrics),
        )

        await self._update_progress(0.1, "Starting evaluation")

        results: dict[str, Any] = await orchestrator.run_full_evaluation(
            qa_data_dir=qa_data_dir,
            batch_size=batch_size,
            max_files=max_files,
            batch_delay=batch_delay,
            max_questions=max_questions,
            question_ids=question_ids,
        )

        if source_eval_run_id and question_ids:
            await self._update_progress(0.98, "Merging re-processed results into source evaluation")
            await asyncio.to_thread(self._merge_into_source_evaluation, results, source_eval_run_id)
        else:
            await self._update_progress(0.98, "Persisting evaluation artifacts to storage")
            await asyncio.to_thread(self._upload_evaluation_artifacts, results, run_id)

        await self._update_progress(1.0, "Evaluation complete")
        return results

    def _upload_evaluation_artifacts(self, results: dict[str, Any], run_id: str) -> None:
        """Upload local evaluation output files to the configured storage backend.

        The evaluation orchestrator writes to local disk. This method mirrors
        metrics.json and responses.json to ``rag_evaluations/{run_id}/`` under
        DATA_DIR so they are visible to the artifacts API.
        """
        for key in ("metrics_file", "results_file"):
            local_path = results.get(key)
            if not local_path:
                continue
            local = Path(local_path)
            if not local.exists():
                logger.warning("Evaluation artifact not found locally, skipping upload: %s", local_path)
                continue
            # Mirror the relative path: rag_evaluations/{run_id}/{filename}
            storage_path = f"rag_evaluations/{run_id}/{local.name}"
            try:
                self.storage.write_file(storage_path, local.read_bytes())
                logger.info("Uploaded evaluation artifact to storage: %s", storage_path)
            except Exception as e:
                logger.error("Failed to upload evaluation artifact %s: %s", storage_path, e)

    def _merge_into_source_evaluation(self, new_results: dict[str, Any], source_run_id: str) -> None:
        """Merge re-processed results into the source evaluation run.

        Loads the source run's responses.json, replaces matching question_id
        entries with new results, recalculates aggregate metrics, and writes
        both files back to the source run's storage path.
        """
        from qa_evaluation_pipeline.results_storage import ResultsStorage

        source_responses_path = f"rag_evaluations/{source_run_id}/responses.json"
        source_metrics_path = f"rag_evaluations/{source_run_id}/metrics.json"

        # Load source responses
        try:
            source_data = self.storage.read_json(source_responses_path)
        except Exception as e:
            logger.error("Failed to load source responses from %s: %s", source_responses_path, e)
            # Fall back to creating a new run
            run_id = new_results.get("run_id", source_run_id)
            self._upload_evaluation_artifacts(new_results, run_id)
            return

        source_individual = source_data.get("individual_results", [])

        # Load new results from local file
        new_responses_path = new_results.get("results_file")
        if not new_responses_path or not Path(new_responses_path).exists():
            logger.error("New results file not found: %s", new_responses_path)
            return

        new_data = json.loads(Path(new_responses_path).read_text(encoding="utf-8"))
        new_individual = new_data.get("individual_results", [])

        # Build lookup of new results by question_id
        new_by_qid = {r["question_id"]: r for r in new_individual if "question_id" in r}
        replaced_count = 0

        # Replace matching entries in source
        merged = []
        for item in source_individual:
            qid = item.get("question_id", "")
            if qid in new_by_qid:
                merged.append(new_by_qid.pop(qid))
                replaced_count += 1
            else:
                merged.append(item)

        # Append any new question IDs not in source (shouldn't happen, but safe)
        for remaining in new_by_qid.values():
            merged.append(remaining)

        logger.info(
            "Merged %d re-processed results into source run %s (%d total)",
            replaced_count,
            source_run_id,
            len(merged),
        )

        # Update source data
        source_data["individual_results"] = merged
        source_data["evaluation_metadata"]["total_questions_evaluated"] = len(merged)
        source_data["evaluation_metadata"]["successful_evaluations"] = sum(
            1 for r in merged if r.get("status") == "success"
        )
        source_data["evaluation_metadata"]["failed_evaluations"] = sum(1 for r in merged if r.get("status") == "error")

        # Write merged responses back to source
        try:
            self.storage.write_json(source_responses_path, source_data)
            logger.info("Wrote merged responses to %s", source_responses_path)
        except Exception as e:
            logger.error("Failed to write merged responses: %s", e)
            return

        # Recalculate metrics from merged results
        try:
            # Use a temporary ResultsStorage just for calculate_aggregate_metrics
            tmp_storage = ResultsStorage(f"rag_evaluations/{source_run_id}", storage=self.storage)
            metrics = tmp_storage.calculate_aggregate_metrics(merged)

            # Preserve timing and mode from existing metrics if available
            try:
                old_metrics = self.storage.read_json(source_metrics_path)
                for key in ("timing_metrics", "doc_type", "evaluation_mode"):
                    if key in old_metrics:
                        metrics[key] = old_metrics[key]
            except Exception:
                pass

            tmp_storage.save_metrics(metrics)
            logger.info("Wrote recalculated metrics to %s", source_metrics_path)
        except Exception as e:
            logger.error("Failed to recalculate/save metrics: %s", e)

        # Clean up temporary local output directory created by the orchestrator
        temp_results_file = new_results.get("results_file")
        if temp_results_file:
            temp_dir = Path(temp_results_file).parent
            if temp_dir.exists() and temp_dir != Path("."):
                import shutil

                try:
                    shutil.rmtree(temp_dir)
                    logger.info("Cleaned up temporary reprocess folder: %s", temp_dir)
                except Exception as e:
                    logger.warning("Failed to clean up temporary folder %s: %s", temp_dir, e)

    async def _run_rejudge(self) -> dict[str, Any]:
        """Re-run only the AI judge scoring on existing evaluation results.

        Loads responses.json from ``source_eval_run_id``, re-scores the
        selected ``question_ids`` using the RAG judge, then writes updated
        scores back into the source evaluation. No CHAIAgent queries are made.
        """
        from qa_evaluation_pipeline.composite_scorer import CompositeScorer
        from qa_evaluation_pipeline.evaluation_orchestrator import EvaluationOrchestrator
        from qa_evaluation_pipeline.llm_judge import (
            create_llm_judge_evaluator,
            get_default_judge_model,
        )
        from qa_evaluation_pipeline.results_storage import ResultsStorage

        source_eval_run_id = self.params.get("source_eval_run_id")
        question_ids = self.params.get("question_ids")

        if not source_eval_run_id or not question_ids:
            raise ValueError("rejudge mode requires source_eval_run_id and question_ids")

        await self._update_progress(0.05, "Loading source evaluation results")

        source_path = f"rag_evaluations/{source_eval_run_id}/responses.json"
        try:
            source_data = self.storage.read_json(source_path)
        except Exception as e:
            raise ValueError(f"Failed to load source evaluation: {e}") from e

        source_individual = source_data.get("individual_results", [])
        target_qids = set(question_ids)

        # Instantiate judges
        await self._update_progress(0.10, "Initializing AI judge")
        evaluation_model = self.params.get("evaluation_model", get_default_judge_model())
        rag_judge = create_llm_judge_evaluator(model_name=evaluation_model)
        composite_scorer = CompositeScorer()

        total = len(target_qids)
        processed = 0

        for i, result in enumerate(source_individual):
            qid = result.get("question_id", "")
            if qid not in target_qids:
                continue

            if self.is_cancelled():
                break

            processed += 1
            progress = 0.10 + (0.85 * processed / total)
            await self._update_progress(progress, f"Re-judging {processed}/{total}: {qid}")

            question = result.get("original_question", "")
            ground_truth = result.get("ground_truth_answer", "")
            rag_answer = result.get("rag_answer", "")
            conversation_context = EvaluationOrchestrator._create_conversation_context(
                question,
                result.get("search_results") or [],
            )

            # --- RAG judge (scores the rag_answer text) ---
            try:
                rag_scores = await rag_judge.evaluate(
                    question=question,
                    ground_truth=ground_truth,
                    rag_answer=rag_answer,
                    conversation_context=conversation_context,
                )
                result["evaluation_scores"]["groundedness_score"] = rag_scores.get("groundedness_score")
                result["evaluation_scores"]["answer_quality_score"] = rag_scores.get("answer_quality_score")
                result["evaluation_scores"]["groundedness_normalized"] = rag_scores.get("groundedness_normalized")
                result["evaluation_scores"]["answer_quality_normalized"] = rag_scores.get("answer_quality_normalized")
                result["evaluation_scores"]["llm_judge_accuracy"] = rag_scores.get("llm_judge_accuracy")
                result["evaluation_scores"]["llm_judge_completeness"] = rag_scores.get("llm_judge_completeness")
                result["evaluation_scores"]["llm_judge_relevance"] = rag_scores.get("llm_judge_relevance")
                result["evaluation_scores"]["llm_judge_clarity"] = rag_scores.get("llm_judge_clarity")
                rag_reasoning = rag_scores.get("llm_judge_reasoning")
                if rag_reasoning:
                    result["rag_judge_reasoning"] = rag_reasoning
                logger.info(
                    "Rejudge RAG: %s groundedness=%s quality=%s",
                    qid,
                    rag_scores.get("groundedness_score"),
                    rag_scores.get("answer_quality_score"),
                )
            except Exception:
                logger.exception("Rejudge RAG judge failed for %s", qid)

            # --- Recalculate composite score ---
            try:
                eval_scores = result.get("evaluation_scores", {})
                composite_input = {
                    "groundedness_normalized": eval_scores.get("groundedness_normalized"),
                    "answer_quality_normalized": eval_scores.get("answer_quality_normalized"),
                    "source_document_recall": eval_scores.get("source_document_recall"),
                }
                new_composite, _ = composite_scorer.calculate_composite_score(composite_input)
                eval_scores["composite_score"] = new_composite
            except Exception:
                logger.exception("Rejudge: composite recalculation failed for %s", qid)

        # Write updated results back to source
        await self._update_progress(0.96, "Saving re-judged results")

        source_data["individual_results"] = source_individual
        source_data["evaluation_metadata"]["successful_evaluations"] = sum(
            1 for r in source_individual if r.get("status") == "success"
        )

        try:
            self.storage.write_json(source_path, source_data)
            logger.info("Wrote re-judged results to %s", source_path)
        except Exception as e:
            raise ValueError(f"Failed to write re-judged results: {e}") from e

        # Recalculate aggregate metrics
        metrics_path = f"rag_evaluations/{source_eval_run_id}/metrics.json"
        try:
            tmp_storage = ResultsStorage(f"rag_evaluations/{source_eval_run_id}", storage=self.storage)
            metrics = tmp_storage.calculate_aggregate_metrics(source_individual)

            try:
                old_metrics = self.storage.read_json(metrics_path)
                for key in ("timing_metrics", "doc_type", "evaluation_mode"):
                    if key in old_metrics:
                        metrics[key] = old_metrics[key]
            except Exception:
                pass

            tmp_storage.save_metrics(metrics)
            logger.info("Wrote recalculated metrics to %s", metrics_path)
        except Exception as e:
            logger.error("Failed to recalculate metrics: %s", e)

        await self._update_progress(1.0, "Re-judge complete")
        return {
            "status": "completed",
            "rejudged_count": processed,
            "total_questions": total,
            "source_eval_run_id": source_eval_run_id,
        }

    async def _fetch_state_from_db(self) -> JobState | None:
        """Fetch current job state from the database or local storage."""
        if self.db_pool is None:
            try:
                return await asyncio.to_thread(
                    lambda: JobState.model_validate(self.storage.read_json(f"jobs/{self.job_id}.json"))
                )
            except Exception:
                return None
        try:
            async with self.db_pool.acquire() as conn:
                from src.db.repository import JobRepository

                repo = JobRepository(conn)
                return await repo.get(self.job_id)
        except BaseException as e:
            logger.warning("Failed to fetch job state from DB: %s", e)
            return None

    async def _update_status(
        self,
        status: JobStatus,
        result: dict[str, Any] | None = None,
        error: str | None = None,
        logs: str | None = None,
    ) -> None:
        """Update job status in the configured state backend."""
        state = await self._fetch_state_from_db()
        if state is None:
            state = JobState(
                job_id=self.job_id,
                job_type=self.job_type,
                params=self.params,
            )

        now = datetime.now(UTC)
        state.status = status

        if status == JobStatus.RUNNING:
            state.started_at = now
        elif status in {JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED}:
            state.completed_at = now

        if result is not None:
            state.result = result
        if error is not None:
            state.error = error
        if logs is not None:
            state.logs = logs

        await self._db_update_status(state)

    async def _update_progress(self, progress: float, message: str) -> None:
        """Update progress in the configured state backend."""
        await self._db_update_progress(min(progress, 1.0), message)

    async def _db_update_status(self, state: JobState) -> None:
        """Persist status update to the configured state backend."""
        if self.db_pool is None:
            await asyncio.to_thread(self.storage.write_json, f"jobs/{state.job_id}.json", state.model_dump(mode="json"))
            return
        try:
            async with self.db_pool.acquire() as conn:
                from src.db.repository import JobRepository

                repo = JobRepository(conn)
                await repo.upsert(state)
        except (asyncio.CancelledError, BaseExceptionGroup):
            logger.warning("DB status update cancelled by cancel scope, using sync fallback")
            self._sync_sql_update_status(state)
        except Exception as e:
            logger.warning(f"DB status update failed ({e}), trying sync SQL fallback")
            self._sync_sql_update_status(state)

    async def _db_update_progress(self, progress: float, message: str) -> None:
        """Persist progress update to the configured state backend."""
        if self.db_pool is None:
            def _update_local_progress() -> None:
                try:
                    state = JobState.model_validate(self.storage.read_json(f"jobs/{self.job_id}.json"))
                except Exception:
                    state = JobState(job_id=self.job_id, job_type=self.job_type, params=self.params)
                state.status = JobStatus.RUNNING
                state.progress = progress
                state.progress_message = message
                self.storage.write_json(f"jobs/{self.job_id}.json", state.model_dump(mode="json"))

            await asyncio.to_thread(_update_local_progress)
            return
        try:
            async with self.db_pool.acquire() as conn:
                from src.db.repository import JobRepository

                repo = JobRepository(conn)
                await repo.update_status(
                    self.job_id,
                    JobStatus.RUNNING,
                    progress=progress,
                    progress_message=message,
                )
        except (asyncio.CancelledError, BaseExceptionGroup):
            logger.warning("DB progress update cancelled by cancel scope")
        except Exception as e:
            logger.warning(f"DB progress update failed: {e}")

    def _sync_sql_update_status(self, state: JobState) -> None:
        """Last-resort status update using synchronous psycopg2.

        Called as a plain sync function (not awaited) so that anyio cancel
        scopes cannot interrupt it. Blocks the event loop briefly but
        guarantees the final status is written.
        """
        if self.db_pool is None:
            return

        try:
            import psycopg2

            from src.utils.config import settings as _s

            db_url = _s.DATABASE_URL
            dsn = db_url.replace("postgresql+asyncpg://", "postgresql://")
            if not dsn:
                return
            conn = psycopg2.connect(dsn, connect_timeout=5)
            try:
                cur = conn.cursor()
                schema = _s.DB_SCHEMA
                cur.execute(
                    f'UPDATE "{schema}"."jobs" SET status=%s, completed_at=%s, result=%s::json, error=%s WHERE job_id=%s',
                    (
                        state.status.value,
                        state.completed_at,
                        json.dumps(state.result) if state.result else None,
                        state.error,
                        state.job_id,
                    ),
                )
                conn.commit()
                cur.close()
                logger.info(f"Sync SQL fallback: updated job {self.job_id} to {state.status.value}")
            finally:
                conn.close()
        except Exception as e:
            logger.error(f"Sync SQL fallback failed: {e}")

    def _ensure_terminal_status_sync(self, status: JobStatus, error: str | None = None) -> None:
        """Guarantee the job is in a terminal state in the DB using synchronous SQL.

        Called from the ``run()`` finally block to cover the case where all
        async DB writes failed and the job would otherwise stay stuck in 'running'.
        Only writes if the DB row is still in a non-terminal state.
        """
        if self.db_pool is None:
            return

        try:
            import psycopg2

            from src.utils.config import settings as _s

            db_url = _s.DATABASE_URL
            dsn = db_url.replace("postgresql+asyncpg://", "postgresql://")
            if not dsn:
                return
            schema = _s.DB_SCHEMA
            with psycopg2.connect(dsn, connect_timeout=5) as conn:
                cur = conn.cursor()
                cur.execute(
                    f'SELECT status FROM "{schema}"."jobs" WHERE job_id=%s',
                    (self.job_id,),
                )
                row = cur.fetchone()
                if row and row[0] not in ("completed", "failed", "cancelled"):
                    cur.execute(
                        f'UPDATE "{schema}"."jobs" SET status=%s, completed_at=%s, error=%s'
                        f" WHERE job_id=%s AND status NOT IN ('completed', 'failed', 'cancelled')",
                        (status.value, datetime.now(UTC), error, self.job_id),
                    )
                    conn.commit()
                    logger.info("Safety-net sync write: job %s → %s", self.job_id, status.value)
                cur.close()
        except Exception as e:
            logger.error("Safety-net sync write failed for job %s: %s", self.job_id, e)
