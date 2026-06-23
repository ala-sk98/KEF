# Air Canada KEF Migration Plan

## Objective

Prepare KEF as an Air Canada RAG evaluation harness. The first benchmark should
measure retrieval quality across multiple documents by sending questions to the
CHAIAgent RAG endpoint and scoring the returned answer plus retrieved context.

## Current Decisions

- No live business tools are in scope.
- KEF should call CHAIAgent for RAG responses rather than duplicating production
  retrieval logic in Python.
- Retrieval quality comes first; answer quality and judge scoring come after the
  baseline retrieval signal is stable.
- The product-team CSV under `data/` is the first seed dataset.
- Generated multi-document QA pairs are still needed, but they should be marked
  separately from curated data.
- Dataset provenance should distinguish `manual_curated`, `agent_generated`,
  and mixed sets.
- GPT-5.5 with `xhigh` reasoning is the judge/generation model; the old
  legacy model path has been removed from active code.

## Target Architecture

- `src/qa_evaluation_pipeline/rag_client.py`: CHAIAgent query adapter.
- `src/qa_evaluation_pipeline/evaluation_orchestrator.py`: runs a QA set through
  RAG, semantic scoring, LLM judging, retrieval metrics, and result storage.
- `src/job_platform`: async job lifecycle for evaluation and QA generation.
- `src/api`: FastAPI routers for jobs, artifacts, config, and health.
- `ui/src`: RAG evaluation console, playground, corpus browser, and gold-set UI.

## Dataset Plan

Use explicit dataset metadata instead of filename conventions.

- `manual_curated`: product-team or human-curated evaluation rows.
- `agent_generated`: rows produced by the QA generation workflow.
- `mixed`: combined sets that preserve row-level provenance.

The product-team CSV importer should normalize each row into `question`,
`ground_truth_answer`, expected source URLs where available, category tags,
source row ID, dataset ID, provenance, and question type.

## Multi-Document QA Generation

Generate questions from groups of related Air Canada documents, not isolated
files. Candidate groups can come from shared topic labels, source URL patterns,
or embedding similarity. The generator should emit structured JSON containing
the question, answer, required source URLs, evidence spans, difficulty, and why
each source is necessary. A verifier pass should reject questions answerable
from one document, unsupported claims, or evidence spans that cannot be found.

## Evaluation Metrics

Start with retrieval metrics:

- source URL recall at k
- multi-source coverage at k
- precision at k
- MRR, MAP, and NDCG
- required-term coverage
- unique source count at k

Add answer-quality metrics only after the retrieval baseline identifies where
the current CHAIAgent path succeeds or fails.

## Implementation Order

1. Finish cleanup and keep git checkpoints.
2. Add dataset provenance to API, storage, and UI.
3. Import the product-team CSV as the first curated seed set.
4. Run a retrieval-only baseline through CHAIAgent.
5. Add structured CHAIAgent retrieval metadata if the existing endpoint does not
   expose enough rank, score, and source detail.
6. Generate and verify the first multi-document QA set.
7. Compare baseline RAG against hybrid/rerank/LightRAG options only after the
   baseline failure modes are visible.
