"""
Unit tests for Prompt Loader
"""

import json
from pathlib import Path
from unittest.mock import Mock, mock_open, patch

import pytest
import yaml

from src.libs.prompt_loader import PromptLoader, get_prompt_loader, load_prompt


class TestPromptLoaderInitialization:
    """Test prompt loader initialization"""

    def test_initialization_with_default_path(self):
        """Test loader initializes with default prompts directory"""
        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader()
            assert loader.prompts_dir.name == "prompts"

    def test_initialization_with_custom_path(self):
        """Test loader initializes with custom prompts directory"""
        custom_path = "/custom/prompts"
        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader(prompts_dir=custom_path)
            assert loader.prompts_dir == Path(custom_path)

    def test_initialization_raises_on_missing_directory(self):
        """Test loader raises error when prompts directory doesn't exist"""
        with patch("libs.prompt_loader.Path.exists", return_value=False):
            with pytest.raises(ValueError, match="Prompts directory not found"):
                PromptLoader()


class TestLoadPrompt:
    """Test prompt loading functionality"""

    def test_load_yaml_prompt(self):
        """Test loading a YAML prompt file"""
        prompt_data = {
            "name": "test_prompt",
            "version": "1.0.0",
            "description": "Test prompt",
            "prompt": "This is a test prompt with {{ variable }}",
        }

        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader()

            with patch("builtins.open", mock_open(read_data=yaml.dump(prompt_data))):
                result = loader.load_prompt("test/test_prompt")

                assert result["name"] == "test_prompt"
                assert result["version"] == "1.0.0"
                assert "{{ variable }}" in result["prompt"]

    def test_load_json_prompt(self):
        """Test loading a JSON prompt file"""
        prompt_data = {
            "name": "test_prompt",
            "version": "1.0.0",
            "description": "Test prompt",
            "prompt": "This is a test prompt",
        }

        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader()

            # Mock YAML file doesn't exist, JSON does
            def exists_side_effect(self):
                return str(self).endswith(".json")

            with patch.object(Path, "exists", exists_side_effect):
                with patch("builtins.open", mock_open(read_data=json.dumps(prompt_data))):
                    result = loader.load_prompt("test/test_prompt")

                    assert result["name"] == "test_prompt"

    def test_load_prompt_raises_on_missing_file(self):
        """Test load_prompt raises error when file not found"""
        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader(prompts_dir="/tmp/prompts")

            # Mock both YAML and JSON files don't exist
            def exists_false(self):
                return False

            with patch.object(Path, "exists", exists_false):
                with pytest.raises(FileNotFoundError, match="Prompt file not found"):
                    loader.load_prompt("nonexistent/prompt")

    def test_load_prompt_validates_required_fields(self):
        """Test load_prompt validates required fields"""
        invalid_prompt = {
            "name": "test_prompt",
            # Missing 'version', 'description', 'prompt'
        }

        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader()

            with patch("builtins.open", mock_open(read_data=yaml.dump(invalid_prompt))):
                with pytest.raises(ValueError, match="missing required field"):
                    loader.load_prompt("test/invalid_prompt")


class TestRenderPrompt:
    """Test prompt rendering with variables"""

    def test_render_prompt_with_variables(self):
        """Test rendering prompt with variable substitution"""
        prompt_data = {
            "name": "test_prompt",
            "version": "1.0.0",
            "description": "Test prompt",
            "prompt": "Hello {{ name }}, you have {{ count }} messages",
            "variables": {"name": "World", "count": 5},
        }

        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader()

            with patch("builtins.open", mock_open(read_data=yaml.dump(prompt_data))):
                rendered = loader.render_prompt("test/test_prompt", name="User", count=10)

                assert "Hello User" in rendered
                assert "10 messages" in rendered

    def test_render_prompt_uses_default_variables(self):
        """Test rendering uses default variables when not provided"""
        prompt_data = {
            "name": "test_prompt",
            "version": "1.0.0",
            "description": "Test prompt",
            "prompt": "Value: {{ value }}",
            "variables": {"value": 42},
        }

        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader()

            with patch("builtins.open", mock_open(read_data=yaml.dump(prompt_data))):
                rendered = loader.render_prompt("test/test_prompt")

                assert "Value: 42" in rendered

    def test_render_prompt_overrides_default_variables(self):
        """Test provided variables override defaults"""
        prompt_data = {
            "name": "test_prompt",
            "version": "1.0.0",
            "description": "Test prompt",
            "prompt": "Value: {{ value }}",
            "variables": {"value": 42},
        }

        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader()

            with patch("builtins.open", mock_open(read_data=yaml.dump(prompt_data))):
                rendered = loader.render_prompt("test/test_prompt", value=100)

                assert "Value: 100" in rendered


class TestAlternativeVersions:
    """Test alternative prompt version support"""

    def test_load_alternative_version(self):
        """Test loading alternative prompt version"""
        prompt_data = {
            "name": "test_prompt",
            "version": "1.0.0",
            "description": "Test prompt",
            "prompt": "Main version",
            "alternatives": {"concise": {"prompt": "Concise version", "description": "Short version"}},
        }

        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader()

            with patch("builtins.open", mock_open(read_data=yaml.dump(prompt_data))):
                result = loader.load_prompt("test/test_prompt", version="concise")

                assert "Concise version" in result["prompt"]
                assert "concise version" in result["description"].lower()

    def test_load_alternative_raises_on_missing_version(self):
        """Test loading raises error for missing alternative version"""
        prompt_data = {
            "name": "test_prompt",
            "version": "1.0.0",
            "description": "Test prompt",
            "prompt": "Main version",
            "alternatives": {},
        }

        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader()

            with patch("builtins.open", mock_open(read_data=yaml.dump(prompt_data))):
                # Code now warns and falls back to default instead of raising
                import logging

                with patch.object(logging.getLogger("src.libs.prompt_loader"), "warning") as mock_warn:
                    result = loader.load_prompt("test/test_prompt", version="nonexistent")
                    assert result is not None  # Falls back to default prompt
                    mock_warn.assert_called_once()


class TestCaching:
    """Test prompt caching functionality"""

    def test_caching_prevents_multiple_loads(self):
        """Test cache prevents loading same prompt multiple times"""
        prompt_data = {
            "name": "test_prompt",
            "version": "1.0.0",
            "description": "Test prompt",
            "prompt": "Cached prompt",
        }

        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader()

            mock_file = mock_open(read_data=yaml.dump(prompt_data))
            with patch("builtins.open", mock_file):
                # First load
                loader.load_prompt("test/test_prompt")
                # Second load should use cache
                loader.load_prompt("test/test_prompt")

                # File should only be opened once
                assert mock_file.call_count == 1

    def test_clear_cache(self):
        """Test cache can be cleared"""
        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader = PromptLoader()
            loader._cache["test"] = {"data": "test"}

            loader.clear_cache()

            assert len(loader._cache) == 0


class TestConvenienceFunctions:
    """Test convenience functions"""

    def test_get_prompt_loader_singleton(self):
        """Test get_prompt_loader returns singleton instance"""
        with patch("libs.prompt_loader.Path.exists", return_value=True):
            loader1 = get_prompt_loader()
            loader2 = get_prompt_loader()

            assert loader1 is loader2

    def test_load_prompt_convenience_function(self):
        """Test load_prompt convenience function"""
        prompt_data = {
            "name": "test_prompt",
            "version": "1.0.0",
            "description": "Test prompt",
            "prompt": "Value: {{ value }}",
            "variables": {"value": 42},
        }

        with patch("libs.prompt_loader.Path.exists", return_value=True):
            with patch("builtins.open", mock_open(read_data=yaml.dump(prompt_data))):
                result = load_prompt("test/test_prompt", value=100)

                assert "Value: 100" in result
