# Repository Guidelines

## Project Structure & Module Organization

This Python 3.12 framework has a FastAPI backend and React/Vite UI. Backend code lives in `src/`: `src/api` contains routers, `src/job_platform` manages jobs, `src/qa_evaluation_pipeline` scores CHAIAgent RAG responses, `src/qa_generation` creates agent-generated evaluation datasets, and shared helpers are in `src/libs`, `src/utils`, and `src/db`. Tests are in `tests/unit`, `tests/integration`, and `tests/evaluation`, with fixtures in `tests/test_utils`. Frontend code lives in `ui/src`; scripts and prompts are in `scripts` and `prompts`. Local seed datasets live in ignored `data/`.

## Build, Test, and Development Commands

- `uv sync --all-extras`: install Python runtime and optional dependencies.
- `uv run python -m src.api`: start the backend directly.
- `cd ui && npm install`: install frontend dependencies.
- `cd ui && npm run dev`: start the Vite development server.
- `cd ui && npm run build`: build the frontend for production.
- `uv run pytest tests/unit`: run fast backend unit tests.
- `uv run pytest tests`: run the full Python test suite.
- `uv run ruff check src tests` / `uv run ruff format src tests`: lint and format.
- `uv run mypy src --config-file mypy.ini`: run type checking.

## Coding Style & Naming Conventions

Use 4-space indentation for Python. Ruff enforces a 120-character line length, import sorting, pyupgrade, bugbear, and naming checks. Use `snake_case` for modules, functions, variables, and test files; `PascalCase` for classes and Pydantic models; and `UPPER_CASE` for constants and environment variables. Frontend components should use `PascalCase` filenames/components and TypeScript types where practical.

## Testing Guidelines

Pytest discovers `test_*.py`, `Test*` classes, and `test_*` functions. Prefer unit tests for new logic and place API tests in `tests/unit/test_api_*.py`. Integration tests may require credentials or external services. The pre-commit pytest hook runs `uv run pytest --cov=src --cov-fail-under=25 tests/unit`.

## Commit & Pull Request Guidelines

Use concise, imperative commit subjects such as `Add evaluation retry handling` and keep unrelated changes separate. Pull requests should include a summary, test evidence, linked issue or task, configuration changes, and screenshots or API examples for UI/API behavior changes.

## Security & Configuration Tips

Copy `.env.example` to `.env` for local settings. Do not commit new credentials, service account JSON files, generated datasets, or local artifacts. Treat `prompts/**/*.yaml` and `.env` values as environment-specific.
