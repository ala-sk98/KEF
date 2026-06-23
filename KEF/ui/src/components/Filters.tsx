import React from 'react';
import { FilterState } from '../types/evaluation';
import { Filter, X } from 'lucide-react';
interface FiltersProps {
  filters: FilterState;
  updateFilter: (key: keyof FilterState, value: string) => void;
  clearFilters: () => void;
  uniqueDocumentSources: string[];
  uniqueCategories: string[];
}
export const Filters: React.FC<FiltersProps> = ({
  filters,
  updateFilter,
  clearFilters,
  uniqueDocumentSources,
  uniqueCategories,
}) => {
  const hasActiveFilters =
  filters.scoreRange !== 'all' ||
  filters.documentSource !== 'all' ||
  filters.category !== 'all';
  return (
    <div className="bg-white p-4 rounded-t-lg border-b border-gray-200 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div className="flex items-center text-gray-700 font-medium">
        <Filter className="h-4 w-4 mr-2" />
        Filters
      </div>

      <div className="flex flex-col sm:flex-row gap-3 flex-1 justify-end flex-wrap">
        <select
          value={filters.scoreRange}
          onChange={(e) => updateFilter('scoreRange', e.target.value)}
          aria-label="Score range filter"
          className="block w-full sm:w-48 pl-3 pr-10 py-2 text-sm border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 rounded-md border">

          <option value="all">All Scores</option>
          <option value="pass">Passing (≥0.7)</option>
          <option value="fail">Failing (&lt;0.7)</option>
          <option value="excellent">Excellent (≥0.9)</option>
          <option value="good">Good (0.8-0.9)</option>
          <option value="acceptable">Acceptable (0.7-0.8)</option>
          <option value="poor">Poor (0.5-0.7)</option>
        </select>

        <select
          value={filters.documentSource}
          onChange={(e) => updateFilter('documentSource', e.target.value)}
          aria-label="Document source filter"
          className="block w-full sm:w-48 pl-3 pr-10 py-2 text-sm border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 rounded-md border">

          <option value="all">All Documents</option>
          {uniqueDocumentSources.map((doc) =>
          <option key={doc} value={doc}>
              {doc}
            </option>
          )}
        </select>

        <select
          value={filters.category}
          onChange={(e) => updateFilter('category', e.target.value)}
          aria-label="Category filter"
          className="block w-full sm:w-48 pl-3 pr-10 py-2 text-sm border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 rounded-md border">

          <option value="all">All Categories</option>
          {uniqueCategories.map((cat) =>
          <option key={cat} value={cat}>
              {cat.
            split('_').
            map((word) => word.charAt(0).toUpperCase() + word.slice(1)).
            join(' ')}
            </option>
          )}
        </select>

        {hasActiveFilters &&
        <button
          onClick={clearFilters}
          className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500">

            <X className="h-4 w-4 mr-1" />
            Clear
          </button>
        }
      </div>
    </div>);

};
