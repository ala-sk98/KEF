#!/usr/bin/env python3
"""
Prompt Loader Library

Centralized prompt management system for loading and rendering AI prompts.

Usage:
    from libs.prompt_loader import PromptLoader, load_prompt

    # Initialize loader
    loader = PromptLoader()

    # Load a prompt
    prompt = loader.load_prompt("qa_generation/question_generator")

    # Render with variables
    rendered = loader.render_prompt(
        "qa_generation/question_generator",
        questions_per_document=10,
        min_question_clarity=0.9
    )

    # Load alternative version
    prompt_alt = loader.load_prompt(
        "qa_generation/question_generator",
        version="concise"
    )
"""

import json
import logging
from pathlib import Path
from typing import Any, Optional

import yaml
from jinja2.sandbox import SandboxedEnvironment

logger = logging.getLogger(__name__)


class PromptLoader:
    """
    Load and manage AI prompts from YAML/JSON files.

    Features:
    - Load prompts from organized directory structure
    - Template variable substitution using Jinja2
    - Support for multiple prompt versions
    - Caching for performance
    - Validation of prompt structure
    """

    def __init__(self, prompts_dir: str | Path | None = None):
        """
        Initialize prompt loader.

        Args:
            prompts_dir: Path to prompts directory (default: project_root/prompts)
        """
        if prompts_dir is None:
            # Default to prompts/ in project root
            # __file__ is src/libs/prompt_loader.py
            # parent -> src/libs
            # parent.parent -> src
            # parent.parent.parent -> project_root
            project_root = Path(__file__).parent.parent.parent
            prompts_dir = project_root / "prompts"

        self.prompts_dir = Path(prompts_dir)

        if not self.prompts_dir.exists():
            raise ValueError(f"Prompts directory not found: {self.prompts_dir}")

        # Cache for loaded prompts
        self._cache: dict[str, dict[str, Any]] = {}

        # Jinja2 environment for template rendering
        self.jinja_env = SandboxedEnvironment(trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True)

        logger.info(f"Prompt loader initialized: {self.prompts_dir}")

    def load_prompt(self, prompt_name: str, version: str | None = None, use_cache: bool = True) -> dict[str, Any]:
        """
        Load a prompt from file.

        Args:
            prompt_name: Prompt identifier (e.g., "qa_generation/question_generator")
            version: Alternative version to load (e.g., "concise", "detailed")
            use_cache: Use cached version if available

        Returns:
            Dictionary with prompt data

        Raises:
            FileNotFoundError: If prompt file not found
            ValueError: If prompt structure invalid
        """
        cache_key = f"{prompt_name}:{version}" if version else prompt_name

        # Check cache
        if use_cache and cache_key in self._cache:
            logger.debug(f"Using cached prompt: {cache_key}")
            return self._cache[cache_key]

        # Build file path (supports both .yaml and .json)
        prompt_path = self.prompts_dir / f"{prompt_name}.yaml"
        if not prompt_path.exists():
            prompt_path = self.prompts_dir / f"{prompt_name}.json"

        if not prompt_path.exists():
            logger.error(f"Prompt file not found: {prompt_name}")
            raise FileNotFoundError(f"Prompt file not found: {prompt_name}")

        # Load file
        with open(prompt_path, encoding="utf-8") as f:
            if prompt_path.suffix == ".yaml":
                data = yaml.safe_load(f)
            else:
                data = json.load(f)

        # Validate structure
        self._validate_prompt(data, prompt_name)

        # If alternative version requested, use it
        if version:
            if "alternatives" in data and version in data["alternatives"]:
                # Replace main prompt with alternative
                alt_data = data["alternatives"][version].copy()
                data["prompt"] = alt_data.get("prompt", data["prompt"])
                data["description"] = f"{data['description']} ({version} version)"
            else:
                logger.warning(f"Alternative version '{version}' not found in {prompt_name}, using default.")

        # Cache and return
        self._cache[cache_key] = data

        logger.info(f"Loaded prompt: {cache_key}")

        return data  # type: ignore[no-any-return]

    def render_prompt(self, prompt_name: str, version: str | None = None, **variables) -> str:
        """
        Load and render a prompt with variable substitution.

        Args:
            prompt_name: Prompt identifier
            version: Alternative version (optional)
            **variables: Variables to substitute in template

        Returns:
            Rendered prompt string
        """

        # Load prompt
        prompt_data = self.load_prompt(prompt_name, version)

        # Get default variables from prompt file
        default_vars = prompt_data.get("variables", {})

        # Merge with provided variables (provided vars take precedence)
        template_vars = {**default_vars, **variables}

        # Render template
        template = self.jinja_env.from_string(prompt_data["prompt"])

        rendered = template.render(**template_vars)

        logger.debug(f"Rendered prompt: {prompt_name} with {len(template_vars)} variables")

        return rendered  # type: ignore[no-any-return]

    def _validate_prompt(self, data: dict[str, Any], prompt_name: str) -> None:
        """
        Validate prompt structure.

        Args:
            data: Prompt data dictionary
            prompt_name: Name for error messages

        Raises:
            ValueError: If structure is invalid
        """
        required_fields = ["name", "version", "description", "prompt"]

        for field in required_fields:
            if field not in data:
                logger.error(f"Prompt {prompt_name} missing required field: {field}")
                raise ValueError(f"Prompt {prompt_name} missing required field: {field}")

        if not isinstance(data["prompt"], str):
            logger.error(f"Prompt {prompt_name} 'prompt' field must be a string")
            raise ValueError(f"Prompt {prompt_name} 'prompt' field must be a string")

    def clear_cache(self) -> None:
        """Clear the prompt cache."""
        self._cache.clear()
        logger.info("Prompt cache cleared")


# Global instance for easy access
_default_loader: PromptLoader | None = None


def get_prompt_loader() -> PromptLoader:
    """
    Get the global PromptLoader instance.

    Returns:
        Shared PromptLoader instance
    """
    global _default_loader

    if _default_loader is None:
        _default_loader = PromptLoader()

    return _default_loader


def load_prompt(prompt_name: str, version: str | None = None, **variables) -> str:
    """
    Convenience function to load and render a prompt.

    Args:
        prompt_name: Prompt identifier
        **variables: Template variables

    Returns:
        Rendered prompt string
    """

    loader = get_prompt_loader()
    return loader.render_prompt(prompt_name, version, **variables)
