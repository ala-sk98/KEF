"""Shared mock utilities for tests."""

from unittest.mock import AsyncMock, MagicMock


def create_mock_llm_agent():
    """Create a mock LLM agent for testing."""
    mock_agent = MagicMock()
    mock_agent.name = "test_agent"
    mock_agent.model = "gpt-5.5"
    return mock_agent


def create_mock_runner(agent=None):
    """Create a mock Runner for testing."""
    mock_runner = AsyncMock()
    mock_runner.agent = agent or create_mock_llm_agent()
    mock_runner.session_service = MagicMock()

    # Mock session
    mock_session = MagicMock()
    mock_session.id = "test_session_123"
    mock_runner.session_service.create_session = AsyncMock(return_value=mock_session)

    return mock_runner
