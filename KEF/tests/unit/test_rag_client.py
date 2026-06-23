"""Tests for the CHAIAgent RAG HTTP client."""

import uuid

import httpx
import pytest

from src.qa_evaluation_pipeline.rag_client import RAGQueryClient


def test_resolve_base_url_to_search_endpoint():
    client = RAGQueryClient("http://localhost:8080")

    assert client.endpoint == "http://localhost:8080/rag/search"


def test_resolve_rag_url_to_search_endpoint():
    client = RAGQueryClient("http://localhost:8080/rag")

    assert client.endpoint == "http://localhost:8080/rag/search"


def test_resolve_base_url_to_answer_endpoint():
    client = RAGQueryClient("http://localhost:8080", answer_endpoint="http://localhost:8080")

    assert client.answer_endpoint == "http://localhost:8080/chat/unified"


def test_resolve_openai_url_to_answer_endpoint():
    client = RAGQueryClient("http://localhost:8080", answer_endpoint="http://localhost:8080/openai")

    assert client.answer_endpoint == "http://localhost:8080/openai/v1/chat/completions"


def test_resolve_unified_chat_answer_endpoint():
    client = RAGQueryClient("http://localhost:8080", answer_endpoint="http://localhost:8080/chat/unified")

    assert client.answer_endpoint == "http://localhost:8080/chat/unified"


def test_default_session_ids_are_plain_uuids():
    client = RAGQueryClient("http://localhost:8080", answer_endpoint="http://localhost:8080/chat/unified")

    session_id = client.session_id_factory()

    assert str(uuid.UUID(session_id)) == session_id


def test_extract_openai_chat_answer():
    answer = RAGQueryClient._extract_openai_chat_answer(
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "You can bring one standard article and one personal item.",
                    }
                }
            ]
        }
    )

    assert answer == "You can bring one standard article and one personal item."


def test_normalize_answer_response_raises_for_openai_error():
    response = httpx.Response(
        200,
        json={"error": {"message": "Model call failed", "type": "internal_error"}},
        headers={"content-type": "application/json"},
    )

    with pytest.raises(RuntimeError, match="Model call failed"):
        RAGQueryClient._normalize_answer_response(response)


def test_normalize_answer_response_rejects_unrecognized_json_payload():
    response = httpx.Response(
        200,
        json={"context": "=== RELEVANT KNOWLEDGE ===\ninternal context"},
        headers={"content-type": "application/json"},
    )

    with pytest.raises(RuntimeError, match="did not return assistant content"):
        RAGQueryClient._normalize_answer_response(response)


def test_normalize_unified_chat_response_returns_last_visible_bubble():
    response = httpx.Response(
        200,
        text=(
            'data:{"type":"delta","content":"Hi there!"}\n\n'
            'data:{"type":"message_complete"}\n\n'
            'data:{"type":"delta","content":"One standard article"}\n\n'
            'data:{"type":"delta","content":" and one personal item."}\n\n'
            'data:{"type":"message_complete"}\n\n'
            'data:{"type":"done"}\n\n'
        ),
        headers={"content-type": "text/event-stream"},
    )

    answer, raw = RAGQueryClient._normalize_answer_response(response)

    assert answer == "One standard article and one personal item."
    assert [event["type"] for event in raw["sse_events"]] == [
        "delta",
        "message_complete",
        "delta",
        "delta",
        "message_complete",
        "done",
    ]


def test_normalize_unified_chat_response_raises_for_stream_error():
    response = httpx.Response(
        200,
        text=(
            'data:{"type":"delta","content":"Hi there!"}\n\n'
            'data:{"type":"error","message":"Model call failed"}\n\n'
            'data:{"type":"done"}\n\n'
        ),
        headers={"content-type": "text/event-stream"},
    )

    with pytest.raises(RuntimeError, match="Model call failed"):
        RAGQueryClient._normalize_answer_response(response)


@pytest.mark.asyncio
async def test_query_uses_answer_endpoint_for_public_answer_and_rag_search_for_context(monkeypatch):
    client = RAGQueryClient("http://chai.local", answer_endpoint="http://chai.local/openai")
    context = """=== RELEVANT KNOWLEDGE ===

[Document 1]
Title: Carry On Baggage
Source: https://www.aircanada.com/carry-on
Internal context chunk.

=== END KNOWLEDGE ===
"""

    async def fake_search(_http_client, question):
        assert question == "What can I carry on?"
        return httpx.Response(200, text=context, headers={"content-type": "text/plain"})

    async def fake_answer(_http_client, question):
        assert question == "What can I carry on?"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "You can bring one standard article and one personal item.",
                        }
                    }
                ]
            },
            headers={"content-type": "application/json"},
        )

    monkeypatch.setattr(client, "_post_search", fake_search)
    monkeypatch.setattr(client, "_post_answer", fake_answer)

    result = await client.query("What can I carry on?")

    assert result.answer == "You can bring one standard article and one personal item."
    assert result.context == context.strip()
    assert result.search_results[0]["metadata"]["title"] == "Carry On Baggage"
    assert result.search_results[0]["metadata"]["source_url"] == "https://www.aircanada.com/carry-on"
    assert "INTERNAL" not in result.answer


def test_parse_chai_context_documents():
    context = """=== RELEVANT KNOWLEDGE ===

[Document 1]
Title: Refunds
Source: https://www.aircanada.com/refunds.html
First policy chunk.

[Document 2]
Second policy chunk.

=== END KNOWLEDGE ===
Sources:
   1. [Doc](https://example.com)
"""

    results = RAGQueryClient._context_to_search_results(context)

    assert results[0]["content"].endswith("First policy chunk.")
    assert results[1]["content"] == "Second policy chunk."
    assert [r["rank"] for r in results] == [1, 2]
    assert results[0]["metadata"]["title"] == "Refunds"
    assert results[0]["metadata"]["source_url"] == "https://www.aircanada.com/refunds.html"
    assert results[0]["metadata"]["source_index"] == 1
    assert results[0]["metadata"]["source_label"] == "Document 1"


def test_parse_chai_context_uses_global_rank_for_mixed_sections():
    context = """=== RELEVANT KNOWLEDGE ===

[Document 1]
Title: Refunds
Source: https://www.aircanada.com/refunds.html
Refund chunk.

[Document 2]
Title: Changes
Source: https://www.aircanada.com/changes.html
Change chunk.

[News 1]
Title: Flight deals
Source: https://www.aircanada.com/media/mediafeed/en-ca/tags/737
Fare chunk.

=== END KNOWLEDGE ===
"""

    results = RAGQueryClient._context_to_search_results(context)

    assert [r["rank"] for r in results] == [1, 2, 3]
    assert [r["metadata"]["source_label"] for r in results] == ["Document 1", "Document 2", "News 1"]
    assert results[2]["metadata"]["section"] == "news"
    assert results[2]["metadata"]["source_index"] == 1


def test_normalize_result_preserves_top_level_source_metadata():
    result = RAGQueryClient._normalize_result(
        {
            "text": "Refund policy chunk",
            "score": 0.82,
            "source_url": "https://www.aircanada.com/refunds.html",
            "title": "Refunds",
        },
        rank=1,
    )

    assert result["content"] == "Refund policy chunk"
    assert result["score"] == 0.82
    assert result["metadata"]["source_url"] == "https://www.aircanada.com/refunds.html"
    assert result["metadata"]["title"] == "Refunds"


def test_normalize_result_extracts_source_metadata_from_content_lines():
    result = RAGQueryClient._normalize_result(
        {
            "content": (
                "Title: Air Canada Refund and Cancellation Policy\n"
                "Source: https://www.aircanada.com/ca/en/aco/home/fly/customer-support/refund-services.html\n"
                "Refund policy chunk"
            ),
            "score": 0.91,
        },
        rank=2,
    )

    assert result["metadata"]["source_url"] == (
        "https://www.aircanada.com/ca/en/aco/home/fly/customer-support/refund-services.html"
    )
    assert result["metadata"]["title"] == "Air Canada Refund and Cancellation Policy"
    assert result["rank"] == 2
