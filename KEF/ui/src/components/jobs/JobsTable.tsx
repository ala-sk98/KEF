import { Link } from 'react-router-dom';
import { XCircle, RotateCcw } from 'lucide-react';
import type { Job } from '../../types/jobs';
import { STATUS_STYLES } from '../StatusBadge';
import { formatDate } from '../../utils/formatDate';

function truncateId(id: string): string {
  return id.length > 12 ? `${id.slice(0, 12)}...` : id;
}

interface JobsTableProps {
  jobs: Job[];
  onCancel: (jobId: string) => void;
  onRetry: (jobId: string) => void;
}

export function JobsTable({ jobs, onCancel, onRetry }: JobsTableProps) {
  if (jobs.length === 0) {
    return <p className="text-gray-500 py-8 text-center">No jobs found.</p>;
  }

  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-gray-200">
        <thead className="bg-gray-50">
          <tr>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Status</th>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Type</th>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Job ID</th>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Created</th>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Progress</th>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Actions</th>
          </tr>
        </thead>
        <tbody className="bg-white divide-y divide-gray-200">
          {jobs.map((job) => (
            <tr key={job.job_id} data-testid={`job-row-${job.job_id}`}>
              <td className="px-4 py-3 whitespace-nowrap">
                <span
                  className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${STATUS_STYLES[job.status] ?? 'bg-gray-100 text-gray-600'}`}
                  data-testid={`status-badge-${job.job_id}`}
                >
                  {job.status}
                </span>
              </td>
              <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-700">{job.job_type}</td>
              <td className="px-4 py-3 whitespace-nowrap text-sm">
                <Link to={`/jobs/${job.job_id}`} className="text-blue-600 hover:text-blue-800 hover:underline">
                  {truncateId(job.job_id)}
                </Link>
              </td>
              <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-500">{formatDate(job.created_at)}</td>
              <td className="px-4 py-3 whitespace-nowrap">
                {job.status === 'running' ? (
                  <div className="flex items-center gap-2">
                    <div className="w-24 bg-gray-200 rounded-full h-2">
                      <div
                        className="bg-blue-600 h-2 rounded-full"
                        style={{ width: `${job.progress * 100}%` }}
                        data-testid={`progress-bar-${job.job_id}`}
                      />
                    </div>
                    <span className="text-xs text-gray-500">{Math.round(job.progress * 100)}%</span>
                  </div>
                ) : (
                  <span className="text-sm text-gray-400">-</span>
                )}
              </td>
              <td className="px-4 py-3 whitespace-nowrap">
                <div className="flex items-center gap-2">
                  {(job.status === 'pending' || job.status === 'running') && (
                    <button
                      onClick={() => {
                        if (window.confirm('Cancel this job? Running work will be lost.')) {
                          onCancel(job.job_id);
                        }
                      }}
                      className="text-red-500 hover:text-red-700 p-1"
                      title="Cancel job"
                      aria-label={`Cancel job ${job.job_id}`}
                    >
                      <XCircle className="h-4 w-4" />
                    </button>
                  )}
                  {job.status === 'failed' && (
                    <button
                      onClick={() => onRetry(job.job_id)}
                      className="text-blue-500 hover:text-blue-700 p-1"
                      title="Retry job"
                      aria-label={`Retry job ${job.job_id}`}
                    >
                      <RotateCcw className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
