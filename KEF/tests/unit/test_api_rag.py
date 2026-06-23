"""Tests for the RAG playground API."""

import httpx
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.dependencies import get_storage
from src.qa_evaluation_pipeline.rag_client import RAGQueryResult
from tests.unit.conftest import override_db_connection


def test_rag_query_endpoint_normalizes_chaiagent_results(storage, mock_conn, monkeypatch):
    captured: dict[str, object] = {}

    class FakeRAGQueryClient:
        def __init__(self, endpoint: str, **_kwargs: object) -> None:
            captured["endpoint"] = endpoint

        async def query(self, question: str) -> RAGQueryResult:
            captured["question"] = question
            return RAGQueryResult(
                answer="Refunds go to the original form of payment.",
                search_results=[
                    {
                        "content": "Refund policy context.",
                        "rank": 1,
                        "score": "0.91",
                        "metadata": {
                            "title": "Refund policy",
                            "source_url": "https://www.aircanada.com/refunds",
                            "embedding_id": "emb-1",
                            "embedding_score": "0.82",
                            "keyword_score": 0.71,
                        },
                    },
                    {
                        "content": "Extra context that should be trimmed by top_k.",
                        "rank": 2,
                        "metadata": {"source_url": "https://www.aircanada.com/extra"},
                    },
                ],
                raw_response={"status": "ok"},
            )

    import src.api.routers.rag as rag_router

    monkeypatch.setattr(rag_router, "RAGQueryClient", FakeRAGQueryClient)
    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    override_db_connection(app, mock_conn)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/rag/query",
            json={
                "query": "Where do refunds go?",
                "top_k": 1,
                "retrieval_mode": "chunk",
                "include_answer": True,
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert captured["question"] == "Where do refunds go?"
    assert data["answer"] == "Refunds go to the original form of payment."
    assert data["context"] == "Refunds go to the original form of payment."
    assert data["raw_response"] == {"status": "ok"}
    assert data["retrieved_chunks"] == [
        {
            "rank": 1,
            "title": "Refund policy",
            "source_url": "https://www.aircanada.com/refunds",
            "embedding_id": "emb-1",
            "text": "Refund policy context.",
            "total_score": 0.91,
            "embedding_score": 0.82,
            "keyword_score": 0.71,
            "matched_expected_source": None,
        }
    ]


def test_rag_query_endpoint_can_omit_answer(storage, mock_conn, monkeypatch):
    captured: dict[str, object] = {}

    class FakeRAGQueryClient:
        def __init__(self, _endpoint: str, **kwargs: object) -> None:
            captured.update(kwargs)

        async def query(self, _question: str) -> RAGQueryResult:
            return RAGQueryResult(answer="Answer text", search_results=[], raw_response="Answer text")

    import src.api.routers.rag as rag_router

    monkeypatch.setattr(rag_router, "RAGQueryClient", FakeRAGQueryClient)
    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    override_db_connection(app, mock_conn)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/rag/query",
            json={"query": "Question", "top_k": 8, "retrieval_mode": "chunk", "include_answer": False},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["answer"] is None
    assert data["context"] == "Answer text"
    assert data["retrieved_chunks"] == []
    assert captured["answer_endpoint"] is None


def test_rag_query_endpoint_drops_non_finite_scores(storage, mock_conn, monkeypatch):
    class FakeRAGQueryClient:
        def __init__(self, _endpoint: str, **_kwargs: object) -> None:
            pass

        async def query(self, _question: str) -> RAGQueryResult:
            return RAGQueryResult(
                answer="Answer text",
                search_results=[
                    {
                        "content": "Context",
                        "rank": 1,
                        "score": "nan",
                        "metadata": {"embedding_score": "inf", "keyword_score": "-inf"},
                    }
                ],
                raw_response={},
            )

    import src.api.routers.rag as rag_router

    monkeypatch.setattr(rag_router, "RAGQueryClient", FakeRAGQueryClient)
    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    override_db_connection(app, mock_conn)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/rag/query",
            json={"query": "Question", "top_k": 8, "retrieval_mode": "chunk", "include_answer": True},
        )

    assert response.status_code == 200
    chunk = response.json()["retrieved_chunks"][0]
    assert chunk["total_score"] is None
    assert chunk["embedding_score"] is None
    assert chunk["keyword_score"] is None


def test_rag_query_endpoint_returns_502_when_chaiagent_fails(storage, mock_conn, monkeypatch):
    class FakeRAGQueryClient:
        def __init__(self, _endpoint: str, **_kwargs: object) -> None:
            pass

        async def query(self, _question: str) -> RAGQueryResult:
            raise httpx.ConnectError("connection refused")

    import src.api.routers.rag as rag_router

    monkeypatch.setattr(rag_router, "RAGQueryClient", FakeRAGQueryClient)
    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    override_db_connection(app, mock_conn)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/rag/query",
            json={"query": "Question", "top_k": 8, "retrieval_mode": "chunk", "include_answer": True},
        )

    assert response.status_code == 502
    assert response.json()["error"] == "rag_query_failed"
