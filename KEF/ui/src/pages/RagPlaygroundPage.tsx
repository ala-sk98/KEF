import { FormEvent, useMemo, useState } from 'react';
import { AlertCircle, Database, ExternalLink, Loader2, Send } from 'lucide-react';
import { queryRag } from '../api/client';
import type { ApiRagQueryRequest, ApiRagQueryResponse, ApiRagRetrievedChunk } from '../api/types';
import { PageHeader } from '../components/PageHeader';

const RETRIEVAL_MODES: ApiRagQueryRequest['retrieval_mode'][] = ['chunk', 'full_document', 'summary'];

function formatScore(value: number | null | undefined): string {
  return typeof value === 'number' ? value.toFixed(4) : '-';
}

function formatMode(mode: ApiRagQueryRequest['retrieval_mode']): string {
  return mode
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');
}

function previewText(value: string, limit = 240): string {
  const clean = value.replace(/\s+/g, ' ').trim();
  if (clean.length <= limit) return clean;
  return `${clean.slice(0, limit).trim()}...`;
}

function ResultTable({ chunks }: { chunks: ApiRagRetrievedChunk[] }) {
  if (chunks.length === 0) {
    return (
      <div className="rounded-md border border-gray-200 bg-gray-50 px-4 py-8 text-center text-sm text-gray-500">
        No retrieved chunks returned.
      </div>
    );
  }

  return (
    <div className="overflow-x-auto rounded-md border border-gray-200 bg-white">
      <table className="min-w-full divide-y divide-gray-200 text-sm">
        <thead className="bg-gray-50">
          <tr>
            {['Rank', 'Title', 'Source', 'Text', 'Embedding ID', 'Total', 'Embedding', 'Keyword'].map((header) => (
              <th
                key={header}
                scope="col"
                className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-gray-500"
              >
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100 bg-white">
          {chunks.map((chunk) => (
            <tr key={`${chunk.rank}-${chunk.embedding_id ?? chunk.source_url ?? chunk.title}`}>
              <td className="whitespace-nowrap px-4 py-3 font-medium text-gray-900">{chunk.rank}</td>
              <td className="min-w-56 px-4 py-3 text-gray-900">
                <div className="max-w-sm truncate" title={chunk.title ?? ''}>
                  {chunk.title || 'Untitled'}
                </div>
              </td>
              <td className="min-w-72 px-4 py-3 text-gray-600">
                {chunk.source_url ? (
                  <a
                    href={chunk.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex max-w-md items-center gap-1 truncate text-blue-700 hover:text-blue-900"
                    title={chunk.source_url}
                  >
                    <span className="truncate">{chunk.source_url}</span>
                    <ExternalLink className="h-3.5 w-3.5 flex-shrink-0" />
                  </a>
                ) : (
                  <span className="text-gray-400">No source</span>
                )}
              </td>
              <td className="min-w-80 px-4 py-3 text-gray-600">
                {chunk.text ? (
                  <div className="max-w-md whitespace-normal leading-6" title={chunk.text}>
                    {previewText(chunk.text)}
                  </div>
                ) : (
                  <span className="text-gray-400">No text</span>
                )}
              </td>
              <td className="max-w-48 truncate px-4 py-3 font-mono text-xs text-gray-600" title={chunk.embedding_id ?? ''}>
                {chunk.embedding_id ?? '-'}
              </td>
              <td className="whitespace-nowrap px-4 py-3 tabular-nums text-gray-900">{formatScore(chunk.total_score)}</td>
              <td className="whitespace-nowrap px-4 py-3 tabular-nums text-gray-600">{formatScore(chunk.embedding_score)}</td>
              <td className="whitespace-nowrap px-4 py-3 tabular-nums text-gray-600">{formatScore(chunk.keyword_score)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function RagPlaygroundPage() {
  const [query, setQuery] = useState('');
  const [topK, setTopK] = useState(8);
  const [retrievalMode, setRetrievalMode] = useState<ApiRagQueryRequest['retrieval_mode']>('chunk');
  const [includeAnswer, setIncludeAnswer] = useState(true);
  const [result, setResult] = useState<ApiRagQueryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isRunning, setIsRunning] = useState(false);

  const canSubmit = query.trim().length > 0 && topK > 0 && !isRunning;
  const rawJson = useMemo(() => (result ? JSON.stringify(result.raw_response ?? result, null, 2) : ''), [result]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canSubmit) return;

    setIsRunning(true);
    setError(null);
    try {
      const response = await queryRag({
        query: query.trim(),
        top_k: topK,
        retrieval_mode: retrievalMode,
        include_answer: includeAnswer,
      });
      setResult(response);
    } catch (err) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'RAG query failed');
    } finally {
      setIsRunning(false);
    }
  }

  return (
    <div className="min-h-full bg-bg">
      <PageHeader title="RAG Playground" />

      <main className="grid grid-cols-1 gap-6 px-8 pb-8 xl:grid-cols-[420px_minmax(0,1fr)]">
        <section className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
          <form onSubmit={handleSubmit} className="space-y-4">
            <label className="block">
              <span className="text-sm font-medium text-gray-700">Query</span>
              <textarea
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                className="mt-1 h-36 w-full resize-y rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
                placeholder="What should happen if..."
              />
            </label>

            <div className="grid grid-cols-2 gap-3">
              <label className="block">
                <span className="text-sm font-medium text-gray-700">Top K</span>
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={topK}
                  onChange={(event) => setTopK(Number(event.target.value))}
                  className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </label>
              <label className="block">
                <span className="text-sm font-medium text-gray-700">Mode</span>
                <select
                  value={retrievalMode}
                  onChange={(event) => setRetrievalMode(event.target.value as ApiRagQueryRequest['retrieval_mode'])}
                  className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
                >
                  {RETRIEVAL_MODES.map((mode) => (
                    <option key={mode} value={mode}>
                      {formatMode(mode)}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label className="flex items-center gap-2 text-sm text-gray-700">
              <input
                type="checkbox"
                checked={includeAnswer}
                onChange={(event) => setIncludeAnswer(event.target.checked)}
                className="h-4 w-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
              />
              Include final answer
            </label>

            <button
              type="submit"
              disabled={!canSubmit}
              className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-gray-400"
            >
              {isRunning ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              {isRunning ? 'Running query' : 'Run query'}
            </button>
          </form>
        </section>

        <section className="space-y-6">
          {error && (
            <div className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {!result && !error && (
            <div className="flex min-h-72 items-center justify-center rounded-lg border border-dashed border-gray-300 bg-white text-center">
              <div>
                <Database className="mx-auto mb-3 h-10 w-10 text-gray-400" />
                <p className="text-sm font-medium text-gray-700">No query run yet</p>
              </div>
            </div>
          )}

          {result && (
            <>
              <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
                <h2 className="text-base font-semibold text-gray-900">CHAIAgent Answer</h2>
                <div className="mt-3 whitespace-pre-wrap break-words text-sm leading-6 text-gray-800">
                  {result.answer || 'No answer returned.'}
                </div>
              </div>

              <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
                <div className="mb-4 flex items-center justify-between gap-3">
                  <h2 className="text-base font-semibold text-gray-900">Retrieved Context</h2>
                  <span className="text-sm text-gray-500">{result.retrieved_chunks.length} chunks</span>
                </div>
                <ResultTable chunks={result.retrieved_chunks} />
              </div>

              <details className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
                <summary className="cursor-pointer text-sm font-medium text-gray-700">Raw response</summary>
                <pre className="mt-3 max-h-96 overflow-auto rounded-md bg-gray-950 p-4 text-xs text-gray-100">
                  {rawJson}
                </pre>
              </details>
            </>
          )}
        </section>
      </main>
    </div>
  );
}
