import React, { useMemo, useState } from 'react';
import { ResponseData } from '../types/evaluation';
import { ChevronRight, RotateCcw } from 'lucide-react';
import { scoreColorClass } from '../utils/scoreColor';

type SortKey = 'question_id' | 'composite' | 'accuracy';

const scoreForColor = (score: number | null | undefined): number | null | undefined =>
  score != null && score > 1 ? score / 5 : score;

const extractQNum = (qid: string): number => {
  const m = qid.match(/_q(\d+)$/);
  return m ? parseInt(m[1], 10) : 0;
};

interface EvaluationTableProps {
  data: ResponseData[];
  onRowClick: (row: ResponseData) => void;
  selectedIds?: Set<string>;
  onSelectionChange?: (ids: Set<string>) => void;
  onReprocessSelected?: () => void;
}

const getSortValue = (row: ResponseData, key: SortKey): number => {
  switch (key) {
    case 'question_id':
      return extractQNum(row.question_id);
    case 'accuracy':
      return row.scores.groundedness_score ?? row.scores.llm_judge_accuracy;
    default:
      return row.scores.composite_score;
  }
};

export const EvaluationTable: React.FC<EvaluationTableProps> = ({
  data,
  onRowClick,
  selectedIds,
  onSelectionChange,
  onReprocessSelected,
}) => {
  const [sortKey, setSortKey] = useState<SortKey>('composite');
  const [sortAsc, setSortAsc] = useState(false);
  const selectable = !!onSelectionChange;

  const sortedData = useMemo(() => {
    const copy = [...data];
    copy.sort((a, b) => {
      const av = getSortValue(a, sortKey);
      const bv = getSortValue(b, sortKey);
      return sortAsc ? av - bv : bv - av;
    });
    return copy;
  }, [data, sortKey, sortAsc]);

  const handleSort = (key: SortKey) => {
    if (key === sortKey) {
      setSortAsc((prev) => !prev);
    } else {
      setSortKey(key);
      setSortAsc(false);
    }
  };

  const renderSortIndicator = (key: SortKey) =>
    sortKey === key ? (
      <span aria-hidden="true" className="ml-1 text-gray-700">
        {sortAsc ? '▲' : '▼'}
      </span>
    ) : null;

  const sortableHeaderClass =
    'px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider cursor-pointer select-none hover:text-gray-700';

  const allVisibleSelected =
    selectable && sortedData.length > 0 && sortedData.every((r) => selectedIds?.has(r.question_id));

  const toggleAll = () => {
    if (!onSelectionChange) return;
    onSelectionChange(allVisibleSelected ? new Set() : new Set(sortedData.map((r) => r.question_id)));
  };

  const toggleOne = (id: string) => {
    if (!onSelectionChange || !selectedIds) return;
    const next = new Set(selectedIds);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    onSelectionChange(next);
  };

  const selectionCount = selectedIds?.size ?? 0;
  const colSpan = 6 + (selectable ? 1 : 0);

  return (
    <div className="overflow-x-auto bg-white rounded-b-lg shadow border border-t-0 border-gray-200">
      {selectable && selectionCount > 0 && (
        <div className="flex items-center gap-3 px-6 py-2 bg-blue-50 border-b border-blue-200">
          <span className="text-sm font-medium text-blue-800">
            {selectionCount} question{selectionCount !== 1 ? 's' : ''} selected
          </span>
          <button
            type="button"
            onClick={onReprocessSelected}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-white bg-blue-600 rounded-md hover:bg-blue-700 transition-colors"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Re-process Selected
          </button>
          <button
            type="button"
            onClick={() => onSelectionChange?.(new Set())}
            className="text-xs text-blue-600 hover:text-blue-800 underline"
          >
            Clear selection
          </button>
        </div>
      )}
      <table className="min-w-full divide-y divide-gray-200">
        <thead className="bg-gray-50">
          <tr>
            {selectable && (
              <th scope="col" className="px-4 py-3 w-10">
                <input
                  type="checkbox"
                  checked={allVisibleSelected}
                  onChange={toggleAll}
                  className="h-4 w-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                  aria-label="Select all visible rows"
                />
              </th>
            )}
            <th
              scope="col"
              aria-sort={sortKey === 'question_id' ? (sortAsc ? 'ascending' : 'descending') : 'none'}
              onClick={() => handleSort('question_id')}
              className={sortableHeaderClass}
            >
              Question ID{renderSortIndicator('question_id')}
            </th>
            <th scope="col" className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
              Question
            </th>
            <th scope="col" className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
              Document
            </th>
            <th
              scope="col"
              aria-sort={sortKey === 'composite' ? (sortAsc ? 'ascending' : 'descending') : 'none'}
              onClick={() => handleSort('composite')}
              className={sortableHeaderClass}
            >
              Composite Score{renderSortIndicator('composite')}
            </th>
            <th
              scope="col"
              aria-sort={sortKey === 'accuracy' ? (sortAsc ? 'ascending' : 'descending') : 'none'}
              onClick={() => handleSort('accuracy')}
              className={sortableHeaderClass}
            >
              Groundedness{renderSortIndicator('accuracy')}
            </th>
            <th scope="col" className="relative px-6 py-3">
              <span className="sr-only">View details</span>
            </th>
          </tr>
        </thead>
        <tbody className="bg-white divide-y divide-gray-200">
          {sortedData.length === 0 ? (
            <tr>
              <td colSpan={colSpan} className="px-6 py-12 text-center text-gray-500">
                No results found matching the current filters.
              </td>
            </tr>
          ) : (
            sortedData.map((row) => {
              const groundedness = row.scores.groundedness_score ?? row.scores.llm_judge_accuracy ?? 0;
              return (
                <tr
                  key={row.question_id}
                  onClick={() => onRowClick(row)}
                  className="hover:bg-blue-50 cursor-pointer transition-colors group"
                >
                  {selectable && (
                    <td className="px-4 py-4 w-10" onClick={(e) => e.stopPropagation()}>
                      <input
                        type="checkbox"
                        checked={selectedIds?.has(row.question_id) ?? false}
                        onChange={() => toggleOne(row.question_id)}
                        className="h-4 w-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                        aria-label={`Select ${row.question_id}`}
                      />
                    </td>
                  )}
                  <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                    Q{extractQNum(row.question_id) || row.question_id}
                  </td>
                  <td className="px-6 py-4 text-sm text-gray-500">
                    <div className="max-w-[250px] truncate" title={row.question}>
                      {row.question}
                    </div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                    {row.document_source}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span className={`px-2.5 py-0.5 inline-flex text-xs leading-5 font-semibold rounded-full ${scoreColorClass(row.scores.composite_score)}`}>
                      {(row.scores.composite_score ?? 0).toFixed(2)}
                    </span>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span className={`px-2.5 py-0.5 inline-flex text-xs leading-5 font-semibold rounded-full ${scoreColorClass(scoreForColor(groundedness))}`}>
                      {groundedness.toFixed(2)}
                    </span>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium">
                    <ChevronRight className="h-5 w-5 text-gray-400 group-hover:text-blue-600 ml-auto" />
                  </td>
                </tr>
              );
            })
          )}
        </tbody>
      </table>
    </div>
  );
};
