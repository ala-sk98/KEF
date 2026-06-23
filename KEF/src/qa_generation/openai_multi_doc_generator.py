"""OpenAI-backed multi-document Q&A generation."""

from __future__ import annotations

import hashlib
import inspect
import json
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from bs4 import BeautifulSoup
from pydantic import SecretStr

from src.job_platform.storage import StorageBackend
from src.libs.prompt_loader import load_prompt
from src.qa_evaluation_pipeline.datasets import DATASET_SCHEMA_VERSION, dataset_storage_path, slugify_dataset_id
from src.qa_evaluation_pipeline.llm_judge import OPENAI_RESPONSES_URL
from src.utils.config import settings
from src.utils.retry_utils import retry_rate_limited_api_call

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int, int], Awaitable[None] | None]

_SUPPORTED_EXTENSIONS = {".txt", ".md", ".html", ".htm", ".json", ".xml"}
_STOPWORDS = {
    "air",
    "canada",
    "aco",
    "home",
    "html",
    "en",
    "ca",
    "www",
    "com",
    "and",
    "the",
    "for",
    "with",
}
_SOURCE_HEADER_PATTERN = re.compile(r"^Source:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
_TITLE_HEADER_PATTERN = re.compile(r"^Title:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
_GENERATION_PARSE_ATTEMPTS = 2


@dataclass(frozen=True)
class SourceDocument:
    document_id: str
    title: str
    source_url: str
    text: str
    file_path: str


class OpenAIMultiDocumentQAGenerator:
    """Generate normalized agent-generated evaluation datasets from related documents."""

    def __init__(
        self,
        *,
        storage: StorageBackend,
        model_name: str | None = None,
        doc_type: str = "air_canada",
        questions_per_group: int = 3,
        dataset_id: str | None = None,
        max_groups: int | None = None,
    ) -> None:
        resolved_model = model_name or settings.OPENAI_MODEL
        if not resolved_model:
            raise RuntimeError("OPENAI_MODEL must be set for OpenAI Q&A generation.")
        api_key = self._secret_value(settings.OPENAI_API_KEY)
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY must be set for OpenAI Q&A generation.")

        self.storage = storage
        self.model_name = resolved_model
        self.api_key = api_key
        self.doc_type = doc_type
        self.questions_per_group = questions_per_group
        self.dataset_id = dataset_id
        self.max_groups = max_groups if max_groups is not None else 25
        self.reasoning_effort = settings.OPENAI_REASONING_EFFORT
        self.max_output_tokens = settings.OPENAI_MAX_OUTPUT_TOKENS
        self.responses_url = OPENAI_RESPONSES_URL

    @staticmethod
    def _secret_value(value: SecretStr | str | None) -> str:
        if value is None:
            return ""
        if isinstance(value, SecretStr):
            return value.get_secret_value()
        return str(value)

    async def generate(
        self,
        *,
        documents_path: str,
        max_files: int | None = None,
        progress_callback: ProgressCallback | None = None,
    ) -> dict[str, Any]:
        documents = self._load_documents(Path(documents_path), max_files=max_files)
        groups = self._build_document_groups(documents)
        if self.max_groups is not None:
            groups = groups[: self.max_groups]

        if not groups:
            return {
                "status": "completed",
                "dataset_source": "agent_generated",
                "dataset_id": None,
                "question_count": 0,
                "statistics": {
                    "total_documents": len(documents),
                    "total_groups": 0,
                    "successful_groups": 0,
                    "failed_groups": 0,
                    "rejected_questions": 0,
                },
            }

        rows: list[dict[str, Any]] = []
        failed_groups = 0
        rejected_questions = 0
        dataset_id = slugify_dataset_id(
            self.dataset_id or f"multi_doc_{self.doc_type}_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}"
        )

        for index, group in enumerate(groups, start=1):
            try:
                raw_items = await self._generate_group_items(group)
            except Exception:
                logger.exception("OpenAI generation failed for document group %s", index)
                failed_groups += 1
                raw_items = []

            valid_items, rejected = self._verify_group_items(raw_items, group)
            rejected_questions += rejected
            for item in valid_items:
                rows.append(self._dataset_row(item, group, dataset_id, len(rows) + 1))

            if progress_callback is not None:
                maybe_awaitable = progress_callback(index, len(groups), failed_groups)
                if inspect.isawaitable(maybe_awaitable):
                    await maybe_awaitable

        artifact = self._dataset_artifact(dataset_id, documents_path, rows, len(documents), len(groups), failed_groups)
        path = dataset_storage_path("agent_generated", dataset_id)
        self.storage.write_json(path, artifact)

        return {
            "status": "completed",
            "dataset_source": "agent_generated",
            "dataset_id": dataset_id,
            "dataset_path": path,
            "question_count": len(rows),
            "statistics": {
                "total_documents": len(documents),
                "total_groups": len(groups),
                "successful_groups": len(groups) - failed_groups,
                "failed_groups": failed_groups,
                "rejected_questions": rejected_questions,
            },
        }

    def _load_documents(self, documents_path: Path, max_files: int | None = None) -> list[SourceDocument]:
        if not documents_path.exists():
            logger.warning("Documents path does not exist: %s", documents_path)
            return []

        files = [
            path
            for path in sorted(documents_path.rglob("*"))
            if path.is_file() and path.suffix.lower() in _SUPPORTED_EXTENSIONS
        ]
        if max_files is not None:
            files = files[:max_files]

        documents: list[SourceDocument] = []
        for path in files:
            text = self._read_text(path)
            if len(text.split()) < 20:
                continue
            source_url = self._header_value(_SOURCE_HEADER_PATTERN, text) or self._source_id(path)
            title = self._header_value(_TITLE_HEADER_PATTERN, text) or path.stem.replace("_", " ").replace("-", " ").title()
            documents.append(
                SourceDocument(
                    document_id=slugify_dataset_id(path.stem),
                    title=title,
                    source_url=source_url,
                    text=text,
                    file_path=str(path),
                )
            )
        return documents

    @staticmethod
    def _header_value(pattern: re.Pattern[str], text: str) -> str:
        match = pattern.search(text)
        return match.group(1).strip() if match else ""

    @staticmethod
    def _read_text(path: Path) -> str:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        suffix = path.suffix.lower()
        if suffix in {".html", ".htm", ".xml"}:
            return BeautifulSoup(raw, "html.parser").get_text(" ", strip=True)
        if suffix == ".json":
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                return raw
            return json.dumps(parsed, ensure_ascii=False)
        return raw

    @staticmethod
    def _source_id(path: Path) -> str:
        raw = path.as_posix()
        match = re.search(r"https?://[^\s]+", raw)
        return match.group(0) if match else path.stem

    def _build_document_groups(self, documents: list[SourceDocument]) -> list[list[SourceDocument]]:
        if len(documents) < 2:
            return []

        pairs: list[tuple[int, int, int]] = []
        for i, left in enumerate(documents):
            left_tokens = self._topic_tokens(left)
            for j in range(i + 1, len(documents)):
                score = len(left_tokens & self._topic_tokens(documents[j]))
                pairs.append((score, i, j))

        groups: list[list[SourceDocument]] = []
        seen_pairs: set[tuple[str, str]] = set()
        for score, i, j in sorted(pairs, key=lambda item: (-item[0], item[1], item[2])):
            if score <= 0 and groups:
                continue
            pair_key = tuple(sorted((documents[i].source_url, documents[j].source_url)))
            if pair_key in seen_pairs:
                continue
            groups.append([documents[i], documents[j]])
            seen_pairs.add(pair_key)

        if not groups:
            groups = [[documents[i], documents[i + 1]] for i in range(len(documents) - 1)]
        return groups

    @staticmethod
    def _topic_tokens(document: SourceDocument) -> set[str]:
        raw = f"{document.title} {document.source_url}"
        return {token for token in re.findall(r"[a-z0-9]+", raw.lower()) if len(token) > 2 and token not in _STOPWORDS}

    async def _generate_group_items(self, group: list[SourceDocument]) -> list[dict[str, Any]]:
        prompt = load_prompt(
            "qa_generation/multi_document_generator",
            questions_per_group=self.questions_per_group,
            document_group=self._render_document_group(group),
        )
        payload: dict[str, Any] = {
            "model": self.model_name,
            "input": [
                {"role": "system", "content": "You create grounded evaluation data. Return JSON only."},
                {"role": "user", "content": prompt.strip()},
            ],
            "reasoning": {"effort": self.reasoning_effort},
            "text": {"format": {"type": "json_object"}},
            "max_output_tokens": self.max_output_tokens,
        }
        errors: list[str] = []
        for attempt in range(1, _GENERATION_PARSE_ATTEMPTS + 1):
            data = await self._post_response(payload)
            try:
                parsed = self._parse_response_text(self._extract_response_text(data))
            except ValueError as exc:
                errors.append(f"attempt {attempt}: {exc}; {self._response_summary(data)}")
                if attempt < _GENERATION_PARSE_ATTEMPTS:
                    logger.warning("Retrying OpenAI generation after unparseable response: %s", errors[-1])
                    continue
                raise ValueError("OpenAI generator response was not parseable. " + " | ".join(errors)) from exc

            items = parsed.get("items", [])
            if isinstance(items, list):
                return items

            errors.append(f"attempt {attempt}: JSON field 'items' was not a list; {self._response_summary(data)}")
            if attempt < _GENERATION_PARSE_ATTEMPTS:
                logger.warning("Retrying OpenAI generation after invalid items payload: %s", errors[-1])
                continue
            raise ValueError("OpenAI generator response did not contain an items list. " + " | ".join(errors))

        return []

    @staticmethod
    def _render_document_group(group: list[SourceDocument]) -> str:
        parts = []
        for index, document in enumerate(group, start=1):
            text = document.text[:7000]
            parts.append(
                f"[Source {index}]\n"
                f"source_url: {document.source_url}\n"
                f"title: {document.title}\n"
                f"content:\n{text}"
            )
        return "\n\n---\n\n".join(parts)

    @retry_rate_limited_api_call
    async def _post_response(self, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=settings.DEFAULT_REQUEST_TIMEOUT) as client:
            response = await client.post(self.responses_url, headers=headers, json=payload)
        if response.status_code >= 400:
            raise RuntimeError(f"OpenAI Responses API failed with status {response.status_code}: {response.text[:500]}")
        return response.json()

    @staticmethod
    def _extract_response_text(response_data: dict[str, Any]) -> str:
        output_text = response_data.get("output_text")
        if isinstance(output_text, str):
            return output_text
        chunks: list[str] = []
        for item in response_data.get("output", []) or []:
            if not isinstance(item, dict):
                continue
            for part in item.get("content", []) or []:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    chunks.append(part["text"])
        return "".join(chunks)

    @staticmethod
    def _parse_response_text(response_text: str) -> dict[str, Any]:
        match = re.search(r"\{.*\}", response_text.strip(), re.DOTALL)
        if not match:
            raise ValueError("OpenAI generator response did not contain a JSON object.")
        data = json.loads(match.group(0))
        if not isinstance(data, dict):
            raise ValueError("OpenAI generator response JSON must be an object.")
        return data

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

    def _verify_group_items(
        self, raw_items: list[dict[str, Any]], group: list[SourceDocument]
    ) -> tuple[list[dict[str, Any]], int]:
        documents_by_source = {document.source_url: document for document in group}
        valid_items = []
        rejected = 0

        for item in raw_items:
            if not isinstance(item, dict):
                rejected += 1
                continue
            question = str(item.get("question", "")).strip()
            answer = str(item.get("answer", "")).strip()
            required_sources = [str(source).strip() for source in item.get("required_sources", []) if source]
            evidence = item.get("evidence", [])
            why = item.get("why_each_source_is_necessary", {})
            single_source_answerable = item.get("single_source_answerable")

            if not question or not answer or len(set(required_sources)) < 2:
                rejected += 1
                continue
            if single_source_answerable is not False:
                rejected += 1
                continue
            if any(source not in documents_by_source for source in required_sources):
                rejected += 1
                continue
            required_source_set = set(required_sources)
            if not isinstance(evidence, list) or not self._evidence_supported(
                evidence, documents_by_source, required_source_set
            ):
                rejected += 1
                continue
            if not isinstance(why, dict) or any(not str(why.get(source, "")).strip() for source in required_sources):
                rejected += 1
                continue
            valid_items.append(item)

        return valid_items, rejected

    @staticmethod
    def _evidence_supported(
        evidence: list[Any],
        documents_by_source: dict[str, SourceDocument],
        required_sources: set[str],
    ) -> bool:
        supported_sources: set[str] = set()
        for item in evidence:
            if not isinstance(item, dict):
                continue
            source = str(item.get("source_url", "")).strip()
            span = str(item.get("span", "")).strip()
            if source not in required_sources:
                continue
            document = documents_by_source.get(source)
            if not document or not span:
                continue
            if span.lower() in document.text.lower():
                supported_sources.add(source)
        return required_sources.issubset(supported_sources)

    def _dataset_row(
        self,
        item: dict[str, Any],
        group: list[SourceDocument],
        dataset_id: str,
        question_number: int,
    ) -> dict[str, Any]:
        required_sources = [str(source) for source in item.get("required_sources", [])]
        document_id = "_".join(document.document_id for document in group)
        digest = hashlib.sha1(f"{dataset_id}|{question_number}|{item.get('question', '')}".encode()).hexdigest()[:10]
        return {
            "question_id": f"{dataset_id}_q{question_number:04d}_{digest}",
            "document_id": document_id,
            "question": str(item["question"]).strip(),
            "answer": str(item["answer"]).strip(),
            "expected_sources": required_sources,
            "question_number": question_number,
            "document_type": self.doc_type,
            "provenance": {
                "dataset_source": "agent_generated",
                "dataset_id": dataset_id,
                "source_file": "openai_multi_document_generator",
            },
            "metadata": {
                "source_documents": [
                    {"source_url": document.source_url, "title": document.title, "file_path": document.file_path}
                    for document in group
                ],
                "evidence": item.get("evidence", []),
                "single_source_answerable": item.get("single_source_answerable", False),
                "question_type": "multi_document",
                "difficulty": item.get("difficulty", "multi_doc"),
                "why_each_source_is_necessary": item.get("why_each_source_is_necessary", {}),
                "generator_model": self.model_name,
            },
        }

    def _dataset_artifact(
        self,
        dataset_id: str,
        documents_path: str,
        rows: list[dict[str, Any]],
        total_documents: int,
        total_groups: int,
        failed_groups: int,
    ) -> dict[str, Any]:
        return {
            "schema_version": DATASET_SCHEMA_VERSION,
            "dataset_id": dataset_id,
            "dataset_source": "agent_generated",
            "display_name": dataset_id.replace("_", " ").title(),
            "doc_type": self.doc_type,
            "created_at": datetime.now(UTC).isoformat(),
            "source_file": documents_path,
            "question_count": len(rows),
            "skipped_count": 0,
            "skipped_rows": [],
            "generation": {
                "strategy": "openai_multi_document",
                "model": self.model_name,
                "questions_per_group": self.questions_per_group,
                "total_documents": total_documents,
                "total_groups": total_groups,
                "failed_groups": failed_groups,
            },
            "items": rows,
        }
