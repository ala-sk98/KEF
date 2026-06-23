"""RAG playground endpoints backed by the CHAIAgent query adapter."""

from __future__ import annotations

import math
from typing import Any

import httpx
from fastapi import APIRouter

from src.api.exceptions import APIError
from src.api.schemas import RagQueryRequest, RagQueryResponse, RagRetrievedChunk
from src.qa_evaluation_pipeline.rag_client import RAGQueryClient, RAGQueryError
from src.utils.config import settings

router = APIRouter(prefix="/api/v1/rag", tags=["rag"])

_SOURCE_KEYS = ("source_url", "url", "source", "uri", "href", "canonical_url", "page_url", "document_url")
_TITLE_KEYS = ("title", "document_title", "name")
_EMBEDDING_ID_KEYS = ("embedding_id", "id", "chunk_id")
_TOTAL_SCORE_KEYS = ("total_score", "score", "similarity", "relevance")
_EMBEDDING_SCORE_KEYS = ("embedding_score", "vector_score", "semantic_score")
_KEYWORD_SCORE_KEYS = ("keyword_score", "lexical_score", "bm25_score")


def _metadata(result: dict[str, Any]) -> dict[str, Any]:
    return result.get("metadata") if isinstance(result.get("metadata"), dict) else {}


def _first_string(result: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    metadata = _metadata(result)
    for container in (result, metadata):
        for key in keys:
            value = container.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def _first_float(result: dict[str, Any], keys: tuple[str, ...]) -> float | None:
    metadata = _metadata(result)
    for container in (result, metadata):
        for key in keys:
            value = container.get(key)
            if isinstance(value, int | float):
                parsed = float(value)
                if math.isfinite(parsed):
                    return parsed
            if isinstance(value, str):
                try:
                    parsed = float(value)
                except ValueError:
                    continue
                if math.isfinite(parsed):
                    return parsed
    return None


def _to_chunk(result: dict[str, Any], fallback_rank: int) -> RagRetrievedChunk:
    rank = result.get("rank")
    return RagRetrievedChunk(
        rank=int(rank) if isinstance(rank, int | float) else fallback_rank,
        title=_first_string(result, _TITLE_KEYS),
        source_url=_first_string(result, _SOURCE_KEYS),
        embedding_id=_first_string(result, _EMBEDDING_ID_KEYS),
        text=str(result.get("content") or ""),
        total_score=_first_float(result, _TOTAL_SCORE_KEYS),
        embedding_score=_first_float(result, _EMBEDDING_SCORE_KEYS),
        keyword_score=_first_float(result, _KEYWORD_SCORE_KEYS),
    )


@router.post("/query", response_model=RagQueryResponse)
async def query_rag(request: RagQueryRequest) -> RagQueryResponse:
    """Query CHAIAgent and normalize retrieved context for the playground UI."""
    client = RAGQueryClient(
        settings.CHAI_AGENT_BASE_URL,
        answer_endpoint=(settings.CHAI_AGENT_ANSWER_URL or None) if request.include_answer else None,
        answer_model=settings.CHAI_AGENT_ANSWER_MODEL,
    )
    try:
        result = await client.query(request.query)
    except httpx.HTTPError as exc:
        raise APIError(status_code=502, error="rag_query_failed", message=str(exc)) from exc
    except RAGQueryError as exc:
        raise APIError(status_code=502, error="rag_query_failed", message=str(exc)) from exc

    retrieved_chunks = [
        _to_chunk(search_result, index)
        for index, search_result in enumerate(result.search_results[: request.top_k], start=1)
    ]
    return RagQueryResponse(
        query=request.query,
        answer=result.answer if request.include_answer else None,
        context=result.context or result.answer,
        retrieved_chunks=retrieved_chunks,
        raw_response=result.raw_response,
    )
