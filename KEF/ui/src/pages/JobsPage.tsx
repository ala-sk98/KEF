import { useState } from 'react';
import { Plus, ChevronLeft, ChevronRight, Wifi } from 'lucide-react';
import { useJobs } from '../hooks/useJobs';
import { JobsTable } from '../components/jobs/JobsTable';
import { CreateJobModal } from '../components/jobs/CreateJobModal';
import { PageHeader } from '../components/PageHeader';
import type { JobStatus, JobType } from '../types/jobs';

export function JobsPage() {
  const {
    jobs,
    total,
    filters,
    setFilters,
    page,
    setPage,
    totalPages,
    pageSize,
    isLoading,
    error,
    createJob,
    cancelJob,
    retryJob,
    isReconnecting,
  } = useJobs();

  const [modalOpen, setModalOpen] = useState(false);

  return (
    <div>
      <PageHeader
        title="Jobs"
        count={total > 0 ? total : undefined}
        meta={
          isReconnecting ? (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-amber-100 text-amber-800 border border-amber-200">
              <Wifi className="h-3 w-3 animate-pulse" />
              Reconnecting…
            </span>
          ) : null
        }
        actions={
          <button
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-700"
          >
            <Plus className="h-4 w-4" />
            New Job
          </button>
        }
      />

      <div className="px-8 pb-8">
      <div className="flex items-center gap-4 mb-4">
        <div>
          <label htmlFor="filter-status" className="block text-xs font-medium text-gray-500 mb-1">
            Status
          </label>
          <select
            id="filter-status"
            value={filters.status ?? ''}
            onChange={(e) => {
              setFilters((prev) => ({ ...prev, status: (e.target.value || undefined) as JobStatus | undefined }));
              setPage(0);
            }}
            className="border border-gray-300 rounded-md px-3 py-1.5 text-sm"
          >
            <option value="">All</option>
            <option value="pending">Pending</option>
            <option value="running">Running</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>
        <div>
          <label htmlFor="filter-type" className="block text-xs font-medium text-gray-500 mb-1">
            Type
          </label>
          <select
            id="filter-type"
            value={filters.job_type ?? ''}
            onChange={(e) => {
              setFilters((prev) => ({ ...prev, job_type: (e.target.value || undefined) as JobType | undefined }));
              setPage(0);
            }}
            className="border border-gray-300 rounded-md px-3 py-1.5 text-sm"
          >
            <option value="">All</option>
            <option value="qa_generation">QA Generation</option>
            <option value="evaluation">Evaluation</option>
          </select>
        </div>
      </div>

      {isLoading && (
        <div className="text-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mx-auto mb-3" />
          <p className="text-gray-500 text-sm">Loading jobs...</p>
        </div>
      )}

      {error && !isLoading && (
        <div className="text-center py-12">
          <p className="text-red-600 font-medium">Failed to load jobs</p>
          <p className="text-gray-500 text-sm mt-1">{error.message}</p>
        </div>
      )}

      {!isLoading && !error && (
        <>
          <div className="bg-white rounded-lg shadow-sm border border-gray-200">
            <JobsTable jobs={jobs} onCancel={cancelJob} onRetry={retryJob} />
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-between mt-4">
              <p className="text-sm text-gray-500">
                Showing {page * pageSize + 1}-{Math.min((page + 1) * pageSize, total)} of {total} jobs
              </p>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => {
                    setPage((p) => Math.max(0, p - 1));
                    window.scrollTo({ top: 0, behavior: 'smooth' });
                  }}
                  disabled={page === 0}
                  className="p-1 rounded border border-gray-300 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
                  aria-label="Previous page"
                >
                  <ChevronLeft className="h-4 w-4" />
                </button>
                <span className="text-sm text-gray-700">
                  Page {page + 1} of {totalPages}
                </span>
                <button
                  onClick={() => {
                    setPage((p) => Math.min(totalPages - 1, p + 1));
                    window.scrollTo({ top: 0, behavior: 'smooth' });
                  }}
                  disabled={page >= totalPages - 1}
                  className="p-1 rounded border border-gray-300 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
                  aria-label="Next page"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}
        </>
      )}

      <CreateJobModal open={modalOpen} onClose={() => setModalOpen(false)} onSubmit={createJob} />
      </div>
    </div>
  );
}
