import React from 'react';
import { Download, Activity } from 'lucide-react';
import { EvaluationRun } from '../types/evaluation';
import { HealthIndicator } from './HealthIndicator';
interface HeaderProps {
  runs: EvaluationRun[];
  selectedRun: string;
  onRunChange: (runId: string) => void;
  onExportCSV: () => void;
}

function getRunModeBadge(run: EvaluationRun | undefined): { label: string; className: string } | null {
  if (!run) return null;
  const docType = run.doc_type?.trim();
  if (docType) {
    return {
      label: docType.toUpperCase(),
      className: 'bg-indigo-100 text-indigo-800'
    };
  }
  const mode = run.evaluation_mode?.trim();
  if (mode) {
    return {
      label: mode,
      className: 'bg-purple-100 text-purple-800'
    };
  }
  return null;
}

export const Header: React.FC<HeaderProps> = ({
  runs,
  selectedRun,
  onRunChange,
  onExportCSV,
}) => {
  const currentRun = runs.find((r) => r.id === selectedRun);
  const badge = getRunModeBadge(currentRun);

  return (
    <header className="bg-white border-b border-gray-200 sticky top-0 z-10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex justify-between items-center h-16">
          <div className="flex items-center">
            <div className="flex-shrink-0 flex items-center bg-blue-50 p-2 rounded-lg mr-3">
              <Activity className="h-6 w-6 text-blue-600" />
            </div>
            <h1 className="text-xl font-bold text-gray-900">
              Knowledge Evaluation Dashboard
            </h1>
          </div>

          <div className="flex items-center space-x-4">
            <HealthIndicator />
            <div className="relative flex items-center gap-2">
              <select
                value={selectedRun}
                onChange={(e) => onRunChange(e.target.value)}
                className="block w-full pl-3 pr-10 py-2 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md bg-gray-50 border cursor-pointer"
                aria-label="Select Evaluation Run">

                {runs.map((run) =>
                <option key={run.id} value={run.id}>
                    {run.label}
                  </option>
                )}
              </select>
              {badge && (
                <span
                  data-testid="run-mode-badge"
                  aria-label={`Run mode: ${badge.label}`}
                  className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium whitespace-nowrap ${badge.className}`}>
                  {badge.label}
                </span>
              )}
            </div>

            <button
              onClick={onExportCSV}
              className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 transition-colors">

              <Download className="h-4 w-4 mr-2" />
              Export CSV
            </button>
          </div>
        </div>
      </div>
    </header>);

};
