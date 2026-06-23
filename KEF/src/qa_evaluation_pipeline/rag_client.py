"""HTTP client for querying the Air Canada CHAIAgent RAG endpoint."""

from __future__ import annotations

import re
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx

_SOURCE_LINE_PATTERN = re.compile(r"(?im)^\s*Source:\s*(\S+)")
_TITLE_LINE_PATTERN = re.compile(r"(?im)^\s*Title:\s*(.+?)\s*$")


@dataclass(frozen=True)
class RAGQueryResult:
    """Normalized response from a RAG query."""

    answer: str
    search_results: list[dict[str, Any]]
    raw_response: Any
    context: str | None = None


class RAGQueryError(RuntimeError):
    """Raised when CHAIAgent returns an unusable RAG or answer response."""


class RAGQueryClient:
    """Thin async client for CHAIAgent retrieval and public-answer APIs."""

    def __init__(
        self,
        endpoint: str,
        timeout: int = 30,
        answer_endpoint: str | None = None,
        answer_model: str = "chai-agent",
        session_id_factory: Callable[[], str] | None = None,
    ) -> None:
        self.endpoint = self._resolve_search_endpoint(endpoint)
        self.timeout = timeout
        self.answer_endpoint = self._resolve_answer_endpoint(answer_endpoint) if answer_endpoint else None
        self.answer_model = answer_model
        self.session_id_factory = session_id_factory or (lambda: str(uuid.uuid4()))

    async def query(self, question: str) -> RAGQueryResult:
        """Send a query and normalize the response for evaluation."""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            if self.answer_endpoint:
                search_response, answer_response = await self._gather_responses(
                    self._post_search(client, question),
                    self._post_answer(client, question),
                )
                search_results, context, search_payload = self._normalize_search_response(search_response)
                answer, answer_payload = self._normalize_answer_response(answer_response)
                return RAGQueryResult(
                    answer=answer,
                    search_results=search_results,
                    raw_response={
                        "answer_response": answer_payload,
                        "search_response": search_payload,
                    },
                    context=context,
                )

            response = await self._post_search(client, question)

        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type.lower():
            payload = response.json()
            answer = self._extract_answer(payload)
            search_results = self._extract_search_results(payload)
            if not search_results and answer:
                search_results = self._context_to_search_results(answer)
            return RAGQueryResult(answer=answer, search_results=search_results, raw_response=payload, context=answer)

        answer = response.text.strip()
        return RAGQueryResult(
            answer=answer,
            search_results=self._context_to_search_results(answer),
            raw_response=answer,
            context=answer,
        )

    @staticmethod
    async def _gather_responses(
        search_request: Awaitable[httpx.Response],
        answer_request: Awaitable[httpx.Response],
    ) -> tuple[httpx.Response, httpx.Response]:
        import asyncio

        return await asyncio.gather(search_request, answer_request)

    async def _post_search(self, client: httpx.AsyncClient, question: str) -> httpx.Response:
        response = await client.post(self.endpoint, json={"query": question})
        response.raise_for_status()
        return response

    async def _post_answer(self, client: httpx.AsyncClient, question: str) -> httpx.Response:
        if not self.answer_endpoint:
            raise RAGQueryError("CHAIAgent answer endpoint is not configured.")
        if self._is_unified_chat_endpoint(self.answer_endpoint):
            response = await client.post(
                self.answer_endpoint,
                json={
                    "sessionId": self.session_id_factory(),
                    "message": question,
                    "source": "kef-evaluation",
                    "language": "en",
                    "platform": "web",
                },
            )
            response.raise_for_status()
            return response

        response = await client.post(
            self.answer_endpoint,
            json={
                "model": self.answer_model,
                "messages": [{"role": "user", "content": question}],
                "stream": False,
                "metadata": {"source": "kef-evaluation"},
            },
            headers={
                "X-Session-Id": self.session_id_factory(),
                "X-Source": "kef-evaluation",
                "X-Language": "en",
            },
        )
        response.raise_for_status()
        return response

    @staticmethod
    def _resolve_search_endpoint(endpoint: str) -> str:
        """Accept either a base URL or a fully-qualified RAG search URL."""
        clean = endpoint.rstrip("/")
        parsed = urlparse(clean)
        path = parsed.path.rstrip("/")
        if path.endswith("/rag"):
            return f"{clean}/search"
        if path:
            return clean
        return f"{clean}/rag/search"

    @staticmethod
    def _resolve_answer_endpoint(endpoint: str) -> str:
        """Accept either a base URL or a fully-qualified OpenAI-compatible chat URL."""
        clean = endpoint.rstrip("/")
        parsed = urlparse(clean)
        path = parsed.path.rstrip("/")
        if path.endswith("/openai"):
            return f"{clean}/v1/chat/completions"
        if path:
            return clean
        return f"{clean}/chat/unified"

    @staticmethod
    def _is_unified_chat_endpoint(endpoint: str) -> bool:
        return urlparse(endpoint.rstrip("/")).path.rstrip("/").endswith("/chat/unified")

    @classmethod
    def _normalize_search_response(cls, response: httpx.Response) -> tuple[list[dict[str, Any]], str, Any]:
        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type.lower():
            payload = response.json()
            context = cls._extract_answer(payload)
            search_results = cls._extract_search_results(payload)
            if not search_results and context:
                search_results = cls._context_to_search_results(context)
            return search_results, context, payload

        context = response.text.strip()
        return cls._context_to_search_results(context), context, context

    @classmethod
    def _normalize_answer_response(cls, response: httpx.Response) -> tuple[str, Any]:
        content_type = response.headers.get("content-type", "")
        if "text/event-stream" in content_type.lower():
            events = cls._parse_sse_events(response.text)
            return cls._extract_unified_chat_answer(events), {"sse_events": events}

        if "application/json" not in content_type.lower():
            return response.text.strip(), response.text.strip()

        payload = response.json()
        error = payload.get("error") if isinstance(payload, dict) else None
        if isinstance(error, dict):
            message = error.get("message") or str(error)
            raise RAGQueryError(f"CHAIAgent answer endpoint returned an error: {message}")
        if error:
            raise RAGQueryError(f"CHAIAgent answer endpoint returned an error: {error}")

        answer = cls._extract_openai_chat_answer(payload) or cls._extract_named_answer(payload)
        if not answer:
            raise RAGQueryError("CHAIAgent answer endpoint did not return assistant content.")
        return answer, payload

    @staticmethod
    def _parse_sse_events(text: str) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        for raw_event in text.replace("\r", "").split("\n\n"):
            data_lines = [
                line.removeprefix("data:").strip() for line in raw_event.split("\n") if line.startswith("data:")
            ]
            if not data_lines:
                continue
            data = "\n".join(data_lines).strip()
            if not data:
                continue
            try:
                payload = httpx.Response(200, content=data).json()
            except ValueError:
                payload = {"type": "raw", "content": data}
            if isinstance(payload, dict):
                events.append(payload)
        return events

    @staticmethod
    def _extract_unified_chat_answer(events: list[dict[str, Any]]) -> str:
        bubbles: list[str] = []
        current = ""
        errors: list[str] = []

        def finish_current() -> None:
            nonlocal current
            if current.strip():
                bubbles.append(current.strip())
            current = ""

        for event in events:
            event_type = event.get("type")
            if event_type == "error":
                message = event.get("message")
                errors.append(str(message or "unknown stream error"))
            elif event_type == "delta":
                current += str(event.get("content") or "")
            elif event_type == "full":
                current = str(event.get("content") or current)
            elif event_type == "widget":
                current += str(event.get("markdown") or event.get("fallback") or "")
            elif event_type == "programmatic_ui":
                current += str(event.get("message") or event.get("title") or "")
            elif event_type == "message_complete":
                finish_current()
            elif event_type == "done":
                finish_current()

        finish_current()

        if errors:
            raise RAGQueryError(f"CHAIAgent unified chat returned an error: {'; '.join(errors)}")
        if not bubbles:
            raise RAGQueryError("CHAIAgent unified chat did not return assistant content.")
        return bubbles[-1]

    @staticmethod
    def _extract_named_answer(payload: Any) -> str:
        if not isinstance(payload, dict):
            return ""
        for key in ("answer", "response", "content", "message", "result"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return ""

    @staticmethod
    def _extract_openai_chat_answer(payload: Any) -> str:
        if not isinstance(payload, dict):
            return ""
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            return ""
        choice = choices[0]
        if not isinstance(choice, dict):
            return ""
        message = choice.get("message")
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, str) and content.strip():
                return content.strip()
        text = choice.get("text")
        if isinstance(text, str) and text.strip():
            return text.strip()
        return ""

    @staticmethod
    def _extract_answer(payload: Any) -> str:
        if isinstance(payload, str):
            return payload.strip()
        if isinstance(payload, dict):
            for key in ("answer", "response", "context", "content", "message", "result"):
                value = payload.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
            return str(payload)
        return str(payload or "")

    @classmethod
    def _extract_search_results(cls, payload: Any) -> list[dict[str, Any]]:
        if not isinstance(payload, dict):
            return []
        for key in (
            "results",
            "documents",
            "sources",
            "chunks",
            "citations",
            "retrieved_chunks",
            "retrievedChunks",
            "context_documents",
        ):
            items = payload.get(key)
            if isinstance(items, list):
                return [cls._normalize_result(item, idx + 1) for idx, item in enumerate(items)]
        return []

    @staticmethod
    def _extract_inline_metadata(content_text: str, metadata: dict[str, Any]) -> dict[str, Any]:
        if not any(key in metadata for key in ("source_url", "url", "source", "document_url")):
            source_match = _SOURCE_LINE_PATTERN.search(content_text)
            if source_match:
                metadata["source_url"] = source_match.group(1).rstrip(").,;")
        if "title" not in metadata:
            title_match = _TITLE_LINE_PATTERN.search(content_text)
            if title_match:
                metadata["title"] = title_match.group(1).strip()
        return metadata

    @staticmethod
    def _normalize_result(item: Any, rank: int) -> dict[str, Any]:
        if not isinstance(item, dict):
            return {"content": str(item), "score": 1.0, "rank": rank, "metadata": {}}

        content = (
            item.get("content")
            or item.get("text")
            or item.get("context")
            or item.get("chunk")
            or item.get("snippet")
            or ""
        )
        score = item.get("score", item.get("similarity", item.get("relevance", 1.0)))
        try:
            score_f = float(score)
        except (TypeError, ValueError):
            score_f = 1.0
        metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        metadata = dict(metadata)
        for key in (
            "source_url",
            "url",
            "source",
            "uri",
            "href",
            "canonical_url",
            "page_url",
            "document_url",
            "title",
            "embedding_id",
        ):
            if key in item and key not in metadata:
                metadata[key] = item[key]
        content_text = str(content)
        metadata = RAGQueryClient._extract_inline_metadata(content_text, metadata)
        return {"content": content_text, "score": score_f, "rank": rank, "metadata": metadata}

    @classmethod
    def _context_to_search_results(cls, context: str) -> list[dict[str, Any]]:
        """Split the CHAIAgent context string into document-like search results."""
        if not context:
            return []

        pattern = re.compile(
            r"\[(Document|News)\s+(\d+)\]\n(.*?)(?=\n\[(?:Document|News)\s+\d+\]\n|\n=== END|\nSources:\n|\Z)",
            re.DOTALL,
        )
        matches = pattern.findall(context)
        if not matches:
            return [{"content": context, "score": 1.0, "rank": 1, "metadata": {}}]

        results: list[dict[str, Any]] = []
        for label, number, content in matches:
            source_index = int(number)
            content_text = content.strip()
            metadata = cls._extract_inline_metadata(
                content_text,
                {
                    "section": label.lower(),
                    "source_index": source_index,
                    "source_label": f"{label} {source_index}",
                },
            )
            results.append(
                {
                    "content": content_text,
                    "score": 1.0,
                    "rank": len(results) + 1,
                    "metadata": metadata,
                }
            )
        return results
