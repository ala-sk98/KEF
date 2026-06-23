import { useState, useMemo, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ExternalLink, FileText, Loader2, Plus, Search } from 'lucide-react';
import { useQaFiles } from '../hooks/useQaFiles';
import { useQaPairs } from '../hooks/useQaPairs';
import { getDocumentPreviewUrl } from '../api/client';
import { QaPairRow } from '../components/qaPairs/QaPairRow';
import { QaPairEditor } from '../components/qaPairs/QaPairEditor';
import { DocTypeSelector } from '../components/DocTypeSelector';
import { PageHeader } from '../components/PageHeader';
import type { QaPair } from '../types/qaPairs';

function qualityColorClasses(score: number | null | undefined): string {
  if (score == null) return 'bg-gray-100 text-gray-600';
  if (score < 0.5) return 'bg-red-100 text-red-800';
  if (score < 0.8) return 'bg-yellow-100 text-yellow-800';
  return 'bg-green-100 text-green-800';
}

function fileDisplayName(file: { display_name?: string; name: string }): string {
  return file.display_name ?? file.name;
}

export function QAPairsPage() {
  const { groups, searchQuery, setSearchQuery, isLoading: filesLoading, error: filesError } = useQaFiles();
  const [searchParams] = useSearchParams();
  const requestedDataset = searchParams.get('dataset');
  const [activeTab, setActiveTab] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<string | null>(null);
  const { pairs, metadata, isLoading: pairsLoading, error: pairsError, addPair, editPair, deletePair } =
    useQaPairs(selectedFile);
  const [showEditor, setShowEditor] = useState(false);
  const [editingPair, setEditingPair] = useState<QaPair | null>(null);
  const [pairCategoryFilter, setPairCategoryFilter] = useState<string | null>(null);

  // Auto-select first tab when groups load
  useEffect(() => {
    if (groups.length > 0 && activeTab === null) {
      setActiveTab(groups[0].category);
    }
  }, [groups, activeTab]);

  useEffect(() => {
    if (!requestedDataset || groups.length === 0) return;
    const targetGroup = groups.find((group) => group.files.some((file) => file.name === requestedDataset));
    if (!targetGroup) return;
    setActiveTab(targetGroup.category);
    setSelectedFile(requestedDataset);
    setPairCategoryFilter(null);
  }, [groups, requestedDataset]);

  const activeGroup = groups.find((g) => g.category === activeTab);

  const selectorOptions = useMemo(
    () => groups.map((g) => ({ value: g.category, label: g.label, count: g.fileCount })),
    [groups],
  );

  const filteredFiles = useMemo(() => {
    if (!activeGroup) return [];
    if (!searchQuery) return activeGroup.files;
    const q = searchQuery.toLowerCase();
    return activeGroup.files.filter((f) => `${f.name} ${f.display_name ?? ''}`.toLowerCase().includes(q));
  }, [activeGroup, searchQuery]);

  function handleTabChange(category: string) {
    setActiveTab(category);
    setSelectedFile(null);
    setSearchQuery('');
    setPairCategoryFilter(null);
  }

  function handleSelectFile(name: string) {
    setSelectedFile(name);
    setPairCategoryFilter(null);
  }

  function handleEdit(pair: QaPair) {
    if (metadata?.read_only) return;
    setEditingPair(pair);
    setShowEditor(true);
  }

  async function handleSave(data: { question: string; answer: string }) {
    if (metadata?.read_only) return;
    if (editingPair) {
      await editPair(editingPair.index, data);
    } else {
      await addPair(data);
    }
    setShowEditor(false);
    setEditingPair(null);
  }

  function handleCancelEditor() {
    setShowEditor(false);
    setEditingPair(null);
  }

  const isDeduplicated = metadata?.is_deduplicated ?? false;
  const isReadOnly = metadata?.read_only ?? false;

  const categoryCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const p of pairs) {
      // For deduplicated banks, group by cluster_topic instead of category
      const cat = isDeduplicated
        ? (p.cluster_topic ?? 'uncategorized')
        : (p.category ?? 'uncategorized');
      counts[cat] = (counts[cat] ?? 0) + 1;
    }
    return counts;
  }, [pairs, isDeduplicated]);

  const categoryKeys = Object.keys(categoryCounts);
  const showCategoryFilter = categoryKeys.length > 1;

  const filteredPairs = pairCategoryFilter
    ? pairs.filter((p) => {
        const cat = isDeduplicated
          ? (p.cluster_topic ?? 'uncategorized')
          : (p.category ?? 'uncategorized');
        return cat === pairCategoryFilter;
      })
    : pairs;

  const totalFiles = groups.reduce((acc, g) => acc + g.fileCount, 0);

  return (
    <div className="h-full flex flex-col">
      <PageHeader title="Gold Sets" count={totalFiles > 0 ? totalFiles : undefined} />

      <div className="px-8 pb-8 flex-1 min-h-0 flex flex-col">
      {/* Tabs */}
      <div className="mb-6">
        <DocTypeSelector
          options={selectorOptions}
          value={activeTab}
          onChange={handleTabChange}
        />
      </div>

      {filesError && !filesLoading && (
        <div role="alert" className="rounded-md bg-red-50 border border-red-200 p-4">
          <p className="text-red-700 font-medium">Failed to load QA files</p>
          <p className="text-red-600 text-sm mt-1">{filesError.message}</p>
        </div>
      )}

      {filesLoading && (
        <div className="text-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-blue-600 mx-auto mb-3" />
          <p className="text-gray-500 text-sm">Loading files...</p>
        </div>
      )}

      {!filesLoading && !filesError && activeGroup && (
        <div className="flex gap-6 h-[calc(100%-8rem)]">
          {/* Left panel: file list */}
          <div className="w-72 flex-shrink-0 border border-gray-200 rounded-lg bg-white flex flex-col overflow-hidden">
            <div className="p-3 border-b border-gray-200 space-y-2">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-gray-700">Files</h2>
                <span className="text-xs text-gray-400">{filteredFiles.length} files</span>
              </div>
              <div className="relative">
                <Search className="absolute left-2 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-gray-400" />
                <input
                  type="text"
                  placeholder="Search files..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-7 pr-2 py-1.5 text-xs border border-gray-200 rounded-md focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
                />
              </div>
            </div>
            <div className="flex-1 overflow-auto divide-y divide-gray-100">
              {filteredFiles.map((file) => (
                <button
                  key={file.name}
                  onClick={() => handleSelectFile(file.name)}
                  className={`w-full text-left px-3 py-2 text-sm hover:bg-gray-50 ${
                    selectedFile === file.name
                      ? 'bg-blue-50 text-blue-700 font-medium'
                      : 'text-gray-700'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <FileText className="h-4 w-4 flex-shrink-0" />
                    <span className="truncate flex-1">{fileDisplayName(file)}</span>
                    {file.read_only && (
                      <span className="inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium bg-cyan-100 text-cyan-700">
                        read-only
                      </span>
                    )}
                    {file.is_deduplicated && (
                      <span className="inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium bg-purple-100 text-purple-700">
                        deduped
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2 mt-1 ml-6">
                    <span className="text-xs text-gray-500">{file.qa_count} pairs</span>
                    {file.num_clusters != null && (
                      <span className="text-xs text-gray-500">{file.num_clusters} clusters</span>
                    )}
                    {file.average_quality != null && (
                      <span
                        className={`inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium ${qualityColorClasses(file.average_quality)}`}
                      >
                        {(file.average_quality ?? 0).toFixed(2)}
                      </span>
                    )}
                  </div>
                </button>
              ))}
              {filteredFiles.length === 0 && (
                <p className="p-4 text-gray-500 text-sm text-center">
                  {searchQuery ? 'No matching files.' : 'No files in this category.'}
                </p>
              )}
            </div>
          </div>

          {/* Right panel: pairs */}
          <div className="flex-1 min-w-0 overflow-auto">
            {!selectedFile && (
              <div className="flex items-center justify-center h-full text-gray-400 text-sm">
                Select a file to view its QA pairs
              </div>
            )}

            {selectedFile && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-lg font-semibold text-gray-800">
                    {metadata?.display_name ?? selectedFile}
                  </h2>
                  {!isReadOnly && (
                    <button
                      onClick={() => {
                        setEditingPair(null);
                        setShowEditor(true);
                      }}
                      className="inline-flex items-center gap-1 px-3 py-1.5 text-sm text-white bg-blue-600 rounded-md hover:bg-blue-700"
                    >
                      <Plus className="h-4 w-4" />
                      Add QA Pair
                    </button>
                  )}
                </div>

                {metadata && (
                  <div className="flex flex-wrap items-center gap-4 p-3 bg-gray-50 rounded-lg border border-gray-200" data-testid="qa-metadata">
                    <div className="text-sm">
                      <span className="text-gray-500">Pairs:</span>{' '}
                      <span className="font-medium text-gray-900">{metadata.qa_count}</span>
                    </div>
                    {metadata.dataset_source && (
                      <div className="text-sm">
                        <span className="text-gray-500">Dataset:</span>{' '}
                        <span className="font-medium text-gray-900">{metadata.dataset_source}</span>
                      </div>
                    )}
                    {metadata.doc_type && (
                      <div className="text-sm">
                        <span className="text-gray-500">Doc Type:</span>{' '}
                        <span className="font-medium text-gray-900">{metadata.doc_type}</span>
                      </div>
                    )}
                    {isReadOnly && (
                      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-cyan-100 text-cyan-700">
                        Read-only dataset
                      </span>
                    )}
                    {metadata.average_quality != null && (
                      <div className="text-sm">
                        <span className="text-gray-500">Avg Quality:</span>{' '}
                        <span className={`inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium ${qualityColorClasses(metadata.average_quality)}`}>
                          {(metadata.average_quality ?? 0).toFixed(2)}
                        </span>
                      </div>
                    )}
                    {metadata.source_document_name && (
                      <div className="text-sm">
                        <span className="text-gray-500">Source:</span>{' '}
                        {metadata.source_doc_type ? (
                          <a
                            href={getDocumentPreviewUrl(metadata.source_doc_type, metadata.source_document_name)}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 font-medium text-blue-600 hover:text-blue-800 hover:underline"
                          >
                            {metadata.source_document_name}
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        ) : (
                          <span className="font-medium text-gray-900">{metadata.source_document_name}</span>
                        )}
                      </div>
                    )}
                  </div>
                )}

                {isDeduplicated && metadata?.clusters && (
                  <div className="flex flex-wrap items-center gap-4 p-3 bg-purple-50 rounded-lg border border-purple-200">
                    <div className="text-sm">
                      <span className="text-purple-600 font-medium">Deduplicated Question Bank</span>
                    </div>
                    <div className="text-sm">
                      <span className="text-gray-500">Clusters:</span>{' '}
                      <span className="font-medium text-gray-900">{metadata.num_clusters}</span>
                    </div>
                  </div>
                )}

                {showCategoryFilter && (
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => setPairCategoryFilter(null)}
                      className={`px-2.5 py-1 text-xs font-medium rounded-full border ${
                        pairCategoryFilter === null
                          ? 'bg-blue-100 text-blue-800 border-blue-300'
                          : 'bg-white text-gray-600 border-gray-300 hover:bg-gray-50'
                      }`}
                    >
                      All ({pairs.length})
                    </button>
                    {categoryKeys.map((cat) => (
                      <button
                        key={cat}
                        onClick={() => setPairCategoryFilter(cat)}
                        className={`px-2.5 py-1 text-xs font-medium rounded-full border ${
                          pairCategoryFilter === cat
                            ? 'bg-blue-100 text-blue-800 border-blue-300'
                            : 'bg-white text-gray-600 border-gray-300 hover:bg-gray-50'
                        }`}
                      >
                        {cat} ({categoryCounts[cat]})
                      </button>
                    ))}
                  </div>
                )}

                {!isReadOnly && showEditor && (
                  <QaPairEditor
                    pair={editingPair ?? undefined}
                    onSave={handleSave}
                    onCancel={handleCancelEditor}
                  />
                )}

                {pairsLoading && (
                  <div className="text-center py-8">
                    <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-blue-600 mx-auto mb-2" />
                    <p className="text-gray-500 text-sm">Loading pairs...</p>
                  </div>
                )}

                {pairsError && !pairsLoading && (
                  <div className="text-center py-8">
                    <p className="text-red-600 font-medium">Failed to load QA pairs</p>
                    <p className="text-gray-500 text-sm mt-1">{pairsError.message}</p>
                  </div>
                )}

                {!pairsLoading && !pairsError && filteredPairs.length === 0 && (
                  <p className="text-gray-500 text-sm py-4">
                    {pairCategoryFilter ? 'No pairs match this filter.' : 'No QA pairs in this file.'}
                  </p>
                )}

                <div className="space-y-2">
                  {filteredPairs.map((pair) => (
                    <QaPairRow
                      key={pair.index}
                      pair={pair}
                      onEdit={handleEdit}
                      onDelete={deletePair}
                      readOnly={isReadOnly}
                    />
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
      </div>
    </div>
  );
}
