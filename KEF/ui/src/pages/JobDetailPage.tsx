import { Link, useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Square, RotateCcw, Clock, CheckCircle, XCircle, Loader } from 'lucide-react';
import { useJobDetail } from '../hooks/useJobDetail';
import { useJobLogs } from '../hooks/useJobLogs';
import { cancelJob, retryJob } from '../api/client';
import { LogViewer } from '../components/jobs/LogViewer';
import { STATUS_STYLES } from '../components/StatusBadge';
import { formatDate } from '../utils/formatDate';

const TYPE_STYLES: Record<string, string> = {
  qa_generation: 'bg-purple-100 text-purple-800',
  evaluation: 'bg-indigo-100 text-indigo-800',
};

function computeDuration(start: string | null, end: string | null): string {
  if (!start) return '-';
  const startTime = new Date(start).getTime();
  const endTime = end ? new Date(end).getTime() : Date.now();
  const seconds = Math.round((endTime - startTime) / 1000);
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.floor(seconds / 60);
  const remaining = seconds % 60;
  return `${minutes}m ${remaining}s`;
}

function TimestampRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center gap-2">
      <Clock className="w-4 h-4 text-gray-400" />
      <span className="text-gray-500">{label}:</span>
      <span className="text-gray-900">{value}</span>
    </div>
  );
}

function generatedDatasetRef(result: Record<string, unknown> | null) {
  const datasetSource = result?.dataset_source;
  const datasetId = result?.dataset_id;
  if (typeof datasetSource !== 'string' || typeof datasetId !== 'string') return null;
  return {
    datasetKey: `${datasetSource}/${datasetId}`,
    questionCount: typeof result?.question_count === 'number' ? result.question_count : null,
  };
}

export function JobDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { job, error, isLoading } = useJobDetail(id!);
  const isRunning = job?.status === 'running' || job?.status === 'pending';
  const { logs, isConnected } = useJobLogs(
    job ? id! : null,
    job?.status === 'running',
  );

  const handleCancel = async () => {
    if (!id) return;
    await cancelJob(id);
  };

  const handleRetry = async () => {
    if (!id) return;
    const newJob = await retryJob(id);
    navigate(`/jobs/${newJob.job_id}`);
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64 text-gray-500">
        <Loader className="w-5 h-5 animate-spin mr-2" />
        Loading job details...
      </div>
    );
  }

  if (error || !job) {
    return (
      <div className="p-6">
        <Link to="/jobs" className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-800 mb-4">
          <ArrowLeft className="w-4 h-4" />
          Back to Jobs
        </Link>
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-800">
          Error loading job: {error?.message ?? 'Job not found'}
        </div>
      </div>
    );
  }

  const generatedDataset = generatedDatasetRef(job.result);

  return (
    <div className="p-6 space-y-6">
      {/* Back link */}
      <Link to="/jobs" className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-800">
        <ArrowLeft className="w-4 h-4" />
        Back to Jobs
      </Link>

      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">{job.job_id}</h1>
          <div className="flex items-center gap-2 mt-2">
            <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${TYPE_STYLES[job.job_type] ?? 'bg-gray-100 text-gray-800'}`}>
              {job.job_type}
            </span>
            <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${STATUS_STYLES[job.status] ?? 'bg-gray-100 text-gray-800'}`}>
              {job.status === 'completed' && <CheckCircle className="w-3 h-3 mr-1" />}
              {job.status === 'failed' && <XCircle className="w-3 h-3 mr-1" />}
              {job.status === 'running' && <Loader className="w-3 h-3 mr-1 animate-spin" />}
              {job.status}
            </span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {isRunning && (
            <button
              onClick={handleCancel}
              className="inline-flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-red-700 bg-red-50 border border-red-200 rounded-lg hover:bg-red-100"
            >
              <Square className="w-4 h-4" />
              Cancel
            </button>
          )}
          {job.status === 'failed' && (
            <button
              onClick={handleRetry}
              className="inline-flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-blue-700 bg-blue-50 border border-blue-200 rounded-lg hover:bg-blue-100"
            >
              <RotateCcw className="w-4 h-4" />
              Retry
            </button>
          )}
        </div>
      </div>

      {/* Info grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Timestamps */}
        <div className="bg-white border border-gray-200 rounded-lg p-4 space-y-3">
          <h2 className="text-sm font-semibold text-gray-700 uppercase tracking-wide">Timestamps</h2>
          <div className="space-y-2 text-sm">
            <TimestampRow label="Created" value={formatDate(job.created_at)} />
            <TimestampRow label="Started" value={formatDate(job.started_at)} />
            <TimestampRow label="Completed" value={formatDate(job.completed_at)} />
            <TimestampRow label="Duration" value={computeDuration(job.started_at, job.completed_at)} />
          </div>
        </div>

        {/* Params */}
        <div className="bg-white border border-gray-200 rounded-lg p-4">
          <h2 className="text-sm font-semibold text-gray-700 uppercase tracking-wide mb-3">Parameters</h2>
          <pre className="bg-gray-50 text-gray-800 text-sm p-3 rounded overflow-auto max-h-48 font-mono">
            {JSON.stringify(job.params, null, 2)}
          </pre>
        </div>
      </div>

      {/* Progress section */}
      {job.status === 'running' && job.progress !== null && (
        <div className="bg-white border border-gray-200 rounded-lg p-4">
          <h2 className="text-sm font-semibold text-gray-700 uppercase tracking-wide mb-3">Progress</h2>
          <div className="space-y-2">
            <div className="flex items-center justify-between text-sm">
              <span className="text-gray-600">{job.progress_message ?? 'Processing...'}</span>
              <span className="font-medium text-gray-900">{Math.round(job.progress * 100)}%</span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-2.5">
              <div
                className="bg-blue-600 h-2.5 rounded-full transition-all duration-300"
                style={{ width: `${job.progress * 100}%` }}
              />
            </div>
          </div>
        </div>
      )}

      {/* Logs section */}
      <div className="bg-white border border-gray-200 rounded-lg p-4">
        <h2 className="text-sm font-semibold text-gray-700 uppercase tracking-wide mb-3">Logs</h2>
        <LogViewer logs={logs} isStreaming={isConnected} />
      </div>

      {/* Results section */}
      {job.status === 'completed' && job.result && (
        <div className="bg-white border border-gray-200 rounded-lg p-4">
          <h2 className="text-sm font-semibold text-gray-700 uppercase tracking-wide mb-3">Results</h2>
          {job.job_type === 'qa_generation' && generatedDataset && (
            <div className="mb-3 rounded-md border border-purple-200 bg-purple-50 p-3 text-sm">
              <div className="font-medium text-purple-900">Generated Dataset</div>
              <div className="mt-1 text-purple-800">
                {generatedDataset.datasetKey}
                {generatedDataset.questionCount != null ? ` · ${generatedDataset.questionCount} questions` : ''}
              </div>
              <Link
                to={`/qa-pairs?dataset=${encodeURIComponent(generatedDataset.datasetKey)}`}
                className="mt-2 inline-flex text-sm font-medium text-purple-700 hover:text-purple-900 hover:underline"
              >
                View in Gold Sets
              </Link>
            </div>
          )}
          <pre className="bg-gray-50 text-gray-800 text-sm p-3 rounded overflow-auto max-h-64 font-mono">
            {JSON.stringify(job.result, null, 2)}
          </pre>
        </div>
      )}

      {/* Error section */}
      {job.status === 'failed' && job.error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <h2 className="text-sm font-semibold text-red-700 uppercase tracking-wide mb-2">Error</h2>
          <p className="text-red-800 text-sm">{job.error}</p>
        </div>
      )}
    </div>
  );
}
