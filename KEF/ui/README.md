# Air Canada RAG Evaluation UI

React + TypeScript frontend for the KEF FastAPI backend. The UI is focused on
RAG evaluation runs, CHAIAgent playground queries, async jobs, corpus browsing,
and gold-set editing.

## Tech Stack

- React 18 with TypeScript
- Vite 7 for local development and production builds
- Tailwind CSS 3 for styling
- Recharts for charts
- React Router 6 for routes
- Vitest, Testing Library, and MSW for tests

## Commands

```bash
npm install
npm run dev
npm run test:run
npm run build
```

The Vite dev server runs at `http://localhost:5173` and proxies `/api` requests
to the FastAPI backend at `http://localhost:8080`.

## Project Structure

```text
ui/src/
  api/          Typed API client, raw API types, and transformers
  components/   Shared dashboard, table, modal, metric, and job components
  hooks/        Data-fetching hooks for runs, jobs, config, and documents
  pages/        Route-level pages
  test/         Vitest setup, MSW handlers, and fixtures
  types/        UI-facing TypeScript types
  utils/        CSV export, score coloring, and formatting helpers
```

## Routes

| Path | Purpose |
| --- | --- |
| `/evaluations` | Evaluation run list |
| `/evaluations/:id` | RAG metrics, trends, filters, and drill-downs |
| `/rag` | Ad-hoc CHAIAgent RAG playground |
| `/jobs` | Async job list |
| `/jobs/:id` | Job status and logs |
| `/documents` | Corpus browser |
| `/qa-pairs` | Gold-set and QA pair browser |
| `/config` | Runtime configuration viewer |

## Data Flow

API responses are fetched by `api/client.ts`, normalized in
`api/transformers.ts`, loaded through hooks, and rendered by page/components.
Components should consume UI types from `types/` rather than raw API shapes.

## Testing Notes

Tests use MSW to intercept network requests, so no backend is required for UI
unit tests. Add fixtures in `src/test/fixtures` when introducing new API shapes,
and keep route/page tests aligned with `src/pages/AppRoutes.tsx`.
