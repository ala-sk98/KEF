import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useEvaluationData } from '../hooks/useEvaluationData';
import { exportToCSV } from '../utils/csvExport';
import { RunHeader } from '../components/RunHeader';
import { KPICards } from '../components/KPICards';
import { Charts } from '../components/Charts';
import { Filters } from '../components/Filters';
import { EvaluationTable } from '../components/EvaluationTable';
import { Pagination } from '../components/Pagination';
import { DrillDownModal } from '../components/DrillDownModal';
import { CrossRunTrends } from '../components/CrossRunTrends';
import { DocumentPerformanceTable } from '../components/DocumentPerformanceTable';
import { RetrievalMetrics } from '../components/RetrievalMetrics';
import { RunMetadataPanel } from '../components/RunMetadataPanel';
import { Tabs, type TabDef } from '../components/Tabs';
import { LayoutDashboard, ListChecks, FileText, Search } from 'lucide-react';
import { shouldShowRetrievalMetrics } from '../utils/retrievalMetricsVisibility';
import { ReprocessModal } from '../components/ReprocessModal';

type DetailTabId = 'overview' | 'responses' | 'documents' | 'retrieval';

export function EvaluationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const {
    runs,
    selectedRun,
    setSelectedRun,
    metrics,
    filters,
    updateFilter,
    clearFilters,
    uniqueDocumentSources,
    uniqueCategories,
    responses,
    pagination,
    setOffset,
    selectedRow,
    setSelectedRow,
    isLoading,
    error,
  } = useEvaluationData();

  // URL is the source of truth: sync :id param into state.
  useEffect(() => {
    if (id && id !== selectedRun) {
      setSelectedRun(id);
    }
  }, [id, selectedRun, setSelectedRun]);

  const handleRunChange = (runId: string) => {
    navigate(`/evaluations/${runId}`);
  };

  const handleExportCSV = () => {
    exportToCSV(responses, `evaluation_export_${selectedRun}.csv`);
  };

  const currentRun = runs.find((r) => r.id === selectedRun);
  const evaluationMode = currentRun?.evaluation_mode ?? '';
  const showRetrievalMetrics = shouldShowRetrievalMetrics(
    metrics?.retrieval_metrics ?? null,
    evaluationMode,
  );

  const [activeTab, setActiveTab] = useState<DetailTabId>('overview');
  const [selectedQuestionIds, setSelectedQuestionIds] = useState<Set<string>>(new Set());
  const [reprocessModalOpen, setReprocessModalOpen] = useState(false);

  const tabs: TabDef[] = useMemo(() => {
    const base: TabDef[] = [
      { id: 'overview', label: 'Overview', icon: <LayoutDashboard className="h-3.5 w-3.5" /> },
      {
        id: 'responses',
        label: 'Responses',
        icon: <ListChecks className="h-3.5 w-3.5" />,
        count: pagination.total > 0 ? pagination.total : null,
      },
      { id: 'documents', label: 'Documents', icon: <FileText className="h-3.5 w-3.5" /> },
    ];
    if (showRetrievalMetrics) {
      base.push({ id: 'retrieval', label: 'Retrieval', icon: <Search className="h-3.5 w-3.5" /> });
    }
    return base;
  }, [pagination.total, showRetrievalMetrics]);

  // If the active tab disappears (e.g. no longer available after data refresh), fall back to overview.
  useEffect(() => {
    if (!tabs.some((t) => t.id === activeTab)) {
      setActiveTab('overview');
    }
  }, [tabs, activeTab]);

  if (isLoading && !metrics) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-600 mx-auto mb-4" />
          <p className="text-gray-600">Loading evaluation data...</p>
        </div>
      </div>
    );
  }

  if (error && !metrics) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center max-w-md">
          <p className="text-red-600 font-medium mb-2">Failed to load evaluation data</p>
          <p className="text-gray-500 text-sm mb-4">{error.message}</p>
          <button
            onClick={() => window.location.reload()}
            className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 text-sm"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-bg font-sans">
      <RunHeader
        runs={runs}
        selectedRun={selectedRun}
        onRunChange={handleRunChange}
        onExportCSV={handleExportCSV}
        metrics={metrics}
      />

      <Tabs
        tabs={tabs}
        active={activeTab}
        onChange={(id) => setActiveTab(id as DetailTabId)}
        paddingX="px-8"
      />

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {activeTab === 'overview' && (
          <div role="tabpanel" id="tabpanel-overview" aria-labelledby="tab-overview">
            {metrics && (
              <>
                {isLoading ? <KPICardsSkeleton /> : <KPICards metrics={metrics} />}
                {!isLoading && (
                  <RunMetadataPanel
                    metadata={metrics.run_metadata}
                  />
                )}
                {isLoading ? <ChartsSkeleton /> : <Charts metrics={metrics} />}
              </>
            )}
            <div className="space-y-8 mb-8">
              <CrossRunTrends currentRunId={selectedRun} />
            </div>
          </div>
        )}

        {activeTab === 'responses' && (
          <div
            role="tabpanel"
            id="tabpanel-responses"
            aria-labelledby="tab-responses"
            className="mb-8 shadow rounded-lg"
          >
            <Filters
              filters={filters}
              updateFilter={updateFilter}
              clearFilters={clearFilters}
              uniqueDocumentSources={uniqueDocumentSources}
              uniqueCategories={uniqueCategories}
            />
            {isLoading && metrics ? (
              <TableSkeleton />
            ) : (
              <EvaluationTable
                data={responses}
                onRowClick={setSelectedRow}
                selectedIds={selectedQuestionIds}
                onSelectionChange={setSelectedQuestionIds}
                onReprocessSelected={() => setReprocessModalOpen(true)}
              />
            )}
            <Pagination
              total={pagination.total}
              limit={pagination.limit}
              offset={pagination.offset}
              onChange={(offset) => {
                setOffset(offset);
                window.scrollTo({ top: 0, behavior: 'smooth' });
              }}
            />
          </div>
        )}

        {activeTab === 'documents' && (
          <div
            role="tabpanel"
            id="tabpanel-documents"
            aria-labelledby="tab-documents"
            className="space-y-8 mb-8"
          >
            <DocumentPerformanceTable responses={responses} documents={metrics?.document_performance} />
          </div>
        )}

        {activeTab === 'retrieval' && showRetrievalMetrics && (
          <div
            role="tabpanel"
            id="tabpanel-retrieval"
            aria-labelledby="tab-retrieval"
            className="space-y-8 mb-8"
          >
            <RetrievalMetrics
              data={metrics?.retrieval_metrics}
              sourceMissSummary={metrics?.source_miss_summary}
              sourceMatchDiagnostics={metrics?.source_match_diagnostics}
            />
          </div>
        )}

      </main>

      <DrillDownModal
        isOpen={!!selectedRow}
        onClose={() => setSelectedRow(null)}
        data={selectedRow}
      />

      <ReprocessModal
        open={reprocessModalOpen}
        onClose={() => setReprocessModalOpen(false)}
        selectedRows={responses.filter((r) => selectedQuestionIds.has(r.question_id))}
        docType={currentRun?.doc_type ?? ''}
        sourceRunId={selectedRun}
        onJobCreated={() => {
          setSelectedQuestionIds(new Set());
          navigate(`/jobs`);
        }}
      />
    </div>
  );
}

function KPICardsSkeleton() {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
      {Array.from({ length: 4 }).map((_, i) => (
        <div key={i} className="bg-white p-5 rounded-lg shadow-sm border border-gray-200 animate-pulse">
          <div className="h-3 bg-gray-200 rounded w-24 mb-3" />
          <div className="h-8 bg-gray-200 rounded w-16" />
        </div>
      ))}
    </div>
  );
}

function ChartsSkeleton() {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
      {Array.from({ length: 2 }).map((_, i) => (
        <div key={i} className="bg-white p-5 rounded-lg shadow-sm border border-gray-200 animate-pulse">
          <div className="h-4 bg-gray-200 rounded w-32 mb-4" />
          <div className="h-56 bg-gray-100 rounded" />
        </div>
      ))}
    </div>
  );
}

function TableSkeleton() {
  return (
    <div className="bg-white p-4 animate-pulse">
      <div className="h-8 bg-gray-100 rounded mb-3" />
      {Array.from({ length: 6 }).map((_, i) => (
        <div key={i} className="h-10 bg-gray-50 rounded mb-2" />
      ))}
    </div>
  );
}
