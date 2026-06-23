# Knowledge Evaluation Framework

This repository is being migrated into an Air Canada RAG evaluation harness.
The current focus is retrieval quality across multiple documents, using
product-team seed questions in `data/` and future agent-generated multi-document
Q&A sets.

## Current Shape

- `src/api`: FastAPI app, job APIs, config, health checks, and artifact access.
- `src/job_platform`: local job lifecycle and embedded worker execution.
- `src/qa_evaluation_pipeline`: CHAIAgent RAG client, scoring, retrieval
  metrics, and result storage.
- `src/qa_generation`: OpenAI multi-document Q&A generation for agent-generated
  evaluation datasets.
- `ui/src`: React/Vite evaluation console.
- `Plans/air-canada-kef-migration-plan.md`: active migration plan.

## Local Commands

```bash
uv sync --all-extras
uv run python -m src.api
uv run pytest tests/unit
cd ui && npm install
cd ui && npm run dev
cd ui && npm run build
```

## Migration Notes

Previous-client deployment files, docs, workflow prototypes, tool catalogs,
document download clients, and extra UI surfaces have been removed. Evaluation
now calls CHAIAgent through the Air Canada RAG endpoint.
