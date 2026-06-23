"""Integration coverage for the RAG playground API contract."""

from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.dependencies import get_storage
from src.job_platform.storage import LocalStorageBackend
from src.qa_evaluation_pipeline.rag_client import RAGQueryResult


def test_rag_playground_endpoint_matches_ui_contract(tmp_path, monkeypatch):
    class FakeRAGQueryClient:
        def __init__(self, _endpoint: str, **_kwargs: object) -> None:
            pass

        async def query(self, question: str) -> RAGQueryResult:
            return RAGQueryResult(
                answer=f"Answer for {question}",
                search_results=[
                    {
                        "content": "Refund policy context with the original form of payment rule.",
                        "rank": 1,
                        "score": 0.91,
                        "metadata": {
                            "title": "Refund policy",
                            "source_url": "https://www.aircanada.com/refunds",
                            "embedding_id": "emb-1",
                        },
                    }
                ],
                raw_response={"status": "ok"},
            )

    import src.api.routers.rag as rag_router

    monkeypatch.setattr(rag_router, "RAGQueryClient", FakeRAGQueryClient)
    app = create_app()
    app.dependency_overrides[get_storage] = lambda: LocalStorageBackend(tmp_path)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/rag/query",
            json={
                "query": "Where do refunds go?",
                "top_k": 8,
                "retrieval_mode": "chunk",
                "include_answer": True,
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "Where do refunds go?"
    assert data["answer"] == "Answer for Where do refunds go?"
    assert data["retrieved_chunks"][0]["source_url"] == "https://www.aircanada.com/refunds"
    assert data["retrieved_chunks"][0]["text"] == "Refund policy context with the original form of payment rule."
