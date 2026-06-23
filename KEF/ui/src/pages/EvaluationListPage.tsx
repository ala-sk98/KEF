import { useState, useMemo } from 'react';
import { Link } from 'react-router-dom';
import { BarChart3, Search, ArrowUpDown, ArrowUp, ArrowDown } from 'lucide-react';
import { useEvaluationRuns } from '../hooks/useEvaluationRuns';
import type { EvaluationRun } from '../types/evaluation';

type SortField = 'created_at' | 'id' | 'doc_type' | 'evaluation_mode';
type SortDirection = 'asc' | 'desc';

function formatDate(dateStr?: string): string {
  if (!dateStr) return '';
  try {
    return new Date(dateStr).toLocaleDateString(undefined, {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return dateStr;
  }
}

export function EvaluationListPage() {
  const { runs, isLoading, error } = useEvaluationRuns();
  const [searchQuery, setSearchQuery] = useState('');
  const [sortField, setSortField] = useState<SortField>('created_at');
  const [sortDirection, setSortDirection] = useState<SortDirection>('desc');

  const handleSort = (field: SortField) => {
    if (sortField === field) {
      setSortDirection((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortField(field);
      setSortDirection(field === 'created_at' ? 'desc' : 'asc');
    }
  };

  const SortIcon = ({ field }: { field: SortField }) => {
    if (sortField !== field) return <ArrowUpDown className="h-3.5 w-3.5 text-gray-400" />;
    return sortDirection === 'asc'
      ? <ArrowUp className="h-3.5 w-3.5 text-blue-600" />
      : <ArrowDown className="h-3.5 w-3.5 text-blue-600" />;
  };

  const filteredAndSorted = useMemo(() => {
    const q = searchQuery.toLowerCase().trim();
    let filtered: EvaluationRun[] = runs;

    if (q) {
      filtered = runs.filter(
        (run) =>
          run.id.toLowerCase().includes(q) ||
          (run.doc_type ?? '').toLowerCase().includes(q) ||
          (run.evaluation_mode ?? '').toLowerCase().includes(q) ||
          (run.label ?? '').toLowerCase().includes(q)
      );
    }

    return [...filtered].sort((a, b) => {
      const dir = sortDirection === 'asc' ? 1 : -1;
      const aVal = (a[sortField] ?? '').toLowerCase();
      const bVal = (b[sortField] ?? '').toLowerCase();
      if (aVal < bVal) return -1 * dir;
      if (aVal > bVal) return 1 * dir;
      return 0;
    });
  }, [runs, searchQuery, sortField, sortDirection]);

  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Evaluations</h1>

      {isLoading && (
        <div className="text-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mx-auto mb-3" />
          <p className="text-gray-500 text-sm">Loading evaluation runs...</p>
        </div>
      )}

      {error && !isLoading && (
        <div className="text-center py-12">
          <p className="text-red-600 font-medium">Failed to load evaluation runs</p>
          <p className="text-gray-500 text-sm mt-1">{error.message}</p>
        </div>
      )}

      {!isLoading && !error && runs.length === 0 && (
        <p className="text-gray-500">No evaluation runs found.</p>
      )}

      {!isLoading && runs.length > 0 && (
        <>
          <div className="flex flex-col sm:flex-row items-start sm:items-center gap-3 mb-4">
            <div className="relative flex-1 max-w-md">
              <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                <Search className="h-4 w-4 text-gray-400" />
              </div>
              <input
                type="text"
                placeholder="Search by name, data source folder name, mode..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-9 pr-3 py-2 border border-gray-300 rounded-md text-sm focus:ring-1 focus:ring-blue-500 focus:border-blue-500 outline-none"
              />
            </div>
            <div className="flex items-center gap-1.5 text-xs text-gray-500">
              <span>Sort by:</span>
              {([
                ['created_at', 'Date'],
                ['id', 'Name'],
                ['doc_type', 'Folder Name'],
                ['evaluation_mode', 'Mode'],
              ] as [SortField, string][]).map(([field, label]) => (
                <button
                  key={field}
                  onClick={() => handleSort(field)}
                  className={`inline-flex items-center gap-1 px-2 py-1 rounded border text-xs font-medium transition-colors ${
                    sortField === field
                      ? 'border-blue-300 bg-blue-50 text-blue-700'
                      : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300'
                  }`}
                >
                  {label}
                  <SortIcon field={field} />
                </button>
              ))}
            </div>
          </div>

          {filteredAndSorted.length === 0 ? (
            <p className="text-gray-500 text-sm py-8 text-center">No evaluations match your search.</p>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {filteredAndSorted.map((run) => (
                <Link
                  key={run.id}
                  to={`/evaluations/${run.id}`}
                  className="block p-5 bg-white rounded-lg shadow-sm border border-gray-200 hover:shadow-md hover:border-blue-300 transition-all"
                >
                  <div className="flex items-start gap-3">
                    <div className="flex-shrink-0 p-2 bg-blue-50 rounded-lg">
                      <BarChart3 className="h-5 w-5 text-blue-600" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <span className="text-sm font-medium text-gray-900 block truncate">
                        {run.id}
                      </span>
                      <div className="flex flex-wrap items-center gap-1.5 mt-2">
                        {run.doc_type && (
                          <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-green-50 text-green-700 border border-green-200">
                            {run.doc_type}
                          </span>
                        )}
                        {run.evaluation_mode && (
                          <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-purple-50 text-purple-700 border border-purple-200">
                            {run.evaluation_mode}
                          </span>
                        )}
                      </div>
                      {run.created_at && (
                        <p className="text-xs text-gray-400 mt-2">{formatDate(run.created_at)}</p>
                      )}
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}
          <p className="text-xs text-gray-400 mt-4">{filteredAndSorted.length} of {runs.length} evaluations</p>
        </>
      )}
    </div>
  );
}
