import { useState, useEffect, useMemo } from 'react';
import { Database, FileText, Loader2, Trash2 } from 'lucide-react';
import { useDocumentTypes } from '../hooks/useDocumentTypes';
import { useDocuments } from '../hooks/useDocuments';
import { useCorpusExportFiles, useCorpusExports, useCorpusExportTypes } from '../hooks/useCorpusExports';
import { getDocumentPreviewUrl, deleteDocument, deleteDocumentType, getCorpusExportPreviewUrl } from '../api/client';
import { getCategoryLabel } from '../utils/categoryLabels';
import { DocTypeSelector } from '../components/DocTypeSelector';
import { PageHeader } from '../components/PageHeader';

type CorpusView = 'documents' | 'exports';

export function DocumentsPage() {
  const { types, isLoading: typesLoading, refetch: refetchTypes } = useDocumentTypes();
  const { types: exportTypes, isLoading: exportTypesLoading, error: exportTypesError } = useCorpusExportTypes();
  const [activeTab, setActiveTab] = useState<string | null>(null);
  const [activeExportType, setActiveExportType] = useState<string | null>(null);
  const [selectedExportId, setSelectedExportId] = useState('');
  const [corpusView, setCorpusView] = useState<CorpusView>('documents');
  const { files, isLoading: filesLoading, error, refetch } = useDocuments(activeTab ?? '');
  const {
    exports: corpusExports,
    isLoading: exportsLoading,
    error: exportsError,
  } = useCorpusExports(activeExportType ?? '');
  const {
    files: exportFiles,
    isLoading: exportFilesLoading,
    error: exportFilesError,
  } = useCorpusExportFiles(activeExportType ?? '', selectedExportId);
  const [selectedFile, setSelectedFile] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  // Default to first available type once loaded
  useEffect(() => {
    if (types.length > 0 && activeTab === null) {
      setActiveTab(types[0]);
    }
  }, [types, activeTab]);

  useEffect(() => {
    if (exportTypes.length > 0 && activeExportType === null) {
      setActiveExportType(exportTypes[0]);
    }
  }, [exportTypes, activeExportType]);

  useEffect(() => {
    if (corpusExports.length === 0) {
      setSelectedExportId('');
      setSelectedFile(null);
      return;
    }
    if (!selectedExportId || !corpusExports.some((item) => item.export_id === selectedExportId)) {
      setSelectedExportId(corpusExports[0].export_id);
      setSelectedFile(null);
    }
  }, [corpusExports, selectedExportId]);

  function handleTabChange(tab: string) {
    setActiveTab(tab);
    setSelectedFile(null);
  }

  function handleExportTypeChange(tab: string) {
    setActiveExportType(tab);
    setSelectedExportId('');
    setSelectedFile(null);
  }

  function handleViewChange(view: CorpusView) {
    setCorpusView(view);
    setSelectedFile(null);
  }

  async function handleDeleteFile(file: string) {
    if (!activeTab) return;
    const filename = file.split(/[/\\]/).pop() ?? file;
    if (!confirm(`Delete "${filename}"?`)) return;
    setDeleting(true);
    try {
      await deleteDocument(activeTab, filename);
      if (selectedFile === file) setSelectedFile(null);
      refetch();
    } catch (e) {
      alert(e instanceof Error ? e.message : 'Delete failed');
    } finally {
      setDeleting(false);
    }
  }

  async function handleDeleteAll() {
    if (!activeTab) return;
    if (!confirm(`Delete ALL ${getCategoryLabel(activeTab)} documents? This cannot be undone.`)) return;
    setDeleting(true);
    try {
      const result = await deleteDocumentType(activeTab);
      setSelectedFile(null);
      refetch();
      refetchTypes();
      alert(`Deleted ${result.count} file${result.count !== 1 ? 's' : ''}`);
    } catch (e) {
      alert(e instanceof Error ? e.message : 'Delete failed');
    } finally {
      setDeleting(false);
    }
  }

  const activeTypes = corpusView === 'documents' ? types : exportTypes;
  const activeType = corpusView === 'documents' ? activeTab : activeExportType;
  const activeFiles = corpusView === 'documents' ? files : exportFiles;
  const activeError = corpusView === 'documents' ? error : (exportTypesError ?? exportsError ?? exportFilesError);
  const isLoading =
    corpusView === 'documents'
      ? typesLoading || (activeTab !== null && filesLoading)
      : exportTypesLoading ||
        (activeExportType !== null && exportsLoading) ||
        (activeExportType !== null && selectedExportId !== '' && exportFilesLoading);

  const selectorOptions = useMemo(
    () => activeTypes.map((type) => ({ value: type, label: getCategoryLabel(type) })),
    [activeTypes],
  );

  const selectedExport = corpusExports.find((item) => item.export_id === selectedExportId) ?? null;
  const previewUrl =
    selectedFile && activeType
      ? corpusView === 'documents'
        ? getDocumentPreviewUrl(activeType, selectedFile)
        : selectedExportId
          ? getCorpusExportPreviewUrl(activeType, selectedExportId, selectedFile)
          : ''
      : '';

  return (
    <div className="h-full flex flex-col">
      <PageHeader title="Corpus" count={activeTypes.length > 0 ? activeTypes.length : undefined} />

      <div className="px-8 pb-8 flex-1 min-h-0 flex flex-col">
        <div className="mb-5 inline-flex w-fit rounded-md border border-gray-200 bg-white p-1">
          <button
            type="button"
            onClick={() => handleViewChange('documents')}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-sm font-medium ${
              corpusView === 'documents' ? 'bg-blue-50 text-blue-700' : 'text-gray-600 hover:text-gray-900'
            }`}
          >
            <FileText className="h-4 w-4" />
            Local Documents
          </button>
          <button
            type="button"
            onClick={() => handleViewChange('exports')}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-sm font-medium ${
              corpusView === 'exports' ? 'bg-blue-50 text-blue-700' : 'text-gray-600 hover:text-gray-900'
            }`}
          >
            <Database className="h-4 w-4" />
            Corpus Exports
          </button>
        </div>

        {(corpusView === 'documents' ? typesLoading : exportTypesLoading) ? (
          <div className="text-center py-12">
            <Loader2 className="h-8 w-8 animate-spin text-blue-600 mx-auto mb-3" />
            <p className="text-gray-500 text-sm">Loading corpus types...</p>
          </div>
        ) : activeTypes.length === 0 ? (
          <p className="text-gray-500">
            {corpusView === 'documents' ? 'No document types found' : 'No corpus exports found'}
          </p>
        ) : (
          <>
            <div className="flex items-center justify-between gap-4 mb-6">
              <DocTypeSelector
                options={selectorOptions}
                value={activeType}
                onChange={corpusView === 'documents' ? handleTabChange : handleExportTypeChange}
              />
              {corpusView === 'exports' && corpusExports.length > 0 && (
                <label className="flex items-center gap-2 text-sm text-gray-700">
                  Export
                  <select
                    value={selectedExportId}
                    onChange={(event) => {
                      setSelectedExportId(event.target.value);
                      setSelectedFile(null);
                    }}
                    className="rounded-md border border-gray-300 px-3 py-1.5 text-sm"
                  >
                    {corpusExports.map((item) => (
                      <option key={item.export_id} value={item.export_id}>
                        {item.export_id} ({item.file_count})
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {corpusView === 'documents' && activeTab && files.length > 0 && (
                <button
                  onClick={handleDeleteAll}
                  disabled={deleting}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-red-600 bg-red-50 border border-red-200 rounded-md hover:bg-red-100 disabled:opacity-50"
                >
                  <Trash2 className="h-4 w-4" />
                  Delete All {getCategoryLabel(activeTab)}
                </button>
              )}
            </div>

            {corpusView === 'exports' && selectedExport && (
              <div className="mb-4 rounded-md border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-700">
                <span className="font-medium">{selectedExport.path}</span>
                <span className="ml-2 text-gray-500">{selectedExport.file_count} files</span>
              </div>
            )}

            {activeError && !isLoading && (
              <div role="alert" className="rounded-md bg-red-50 border border-red-200 p-4">
                <p className="text-red-700 font-medium">Failed to load corpus artifacts</p>
                <p className="text-red-600 text-sm mt-1">{activeError.message}</p>
              </div>
            )}

            {isLoading && (
              <div className="text-center py-12">
                <Loader2 className="h-8 w-8 animate-spin text-blue-600 mx-auto mb-3" />
                <p className="text-gray-500 text-sm">Loading documents...</p>
              </div>
            )}

            {!isLoading && !activeError && activeFiles.length === 0 && (
              <p className="text-gray-500">
                {corpusView === 'documents' ? 'No documents found' : 'No corpus export files found'}
              </p>
            )}

            {!isLoading && !activeError && activeFiles.length > 0 && (
              <div className="flex gap-6 h-[calc(100%-8rem)]">
                {/* Left panel: file list */}
                <div className="w-64 flex-shrink-0 border border-gray-200 rounded-lg bg-white overflow-auto">
                  <div className="p-3 border-b border-gray-200">
                    <h2 className="text-sm font-semibold text-gray-700">Files ({activeFiles.length})</h2>
                  </div>
                  <div className="divide-y divide-gray-100">
                    {activeFiles.map((file) => (
                      <div
                        key={file}
                        className={`flex items-center group ${selectedFile === file ? 'bg-blue-50' : 'hover:bg-gray-50'}`}
                      >
                        <button
                          onClick={() => setSelectedFile(file)}
                          className={`flex-1 text-left px-3 py-2 text-sm flex items-center gap-2 ${
                            selectedFile === file ? 'text-blue-700 font-medium' : 'text-gray-700'
                          }`}
                        >
                          <FileText className="h-4 w-4 flex-shrink-0" />
                          <span className="truncate">{file.split(/[/\\]/).pop()}</span>
                        </button>
                        {corpusView === 'documents' && (
                          <button
                            onClick={() => handleDeleteFile(file)}
                            disabled={deleting}
                            className="px-2 py-2 text-gray-400 hover:text-red-600 opacity-0 group-hover:opacity-100 transition-opacity"
                            title="Delete document"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                </div>

                {/* Right panel: document preview */}
                <div className="flex-1 min-w-0 border border-gray-200 rounded-lg bg-white overflow-hidden">
                  {!selectedFile && (
                    <div className="flex items-center justify-center h-full text-gray-400 text-sm">
                      Select a document to preview
                    </div>
                  )}

                  {selectedFile && previewUrl && (
                    <iframe title="Document preview" src={previewUrl} className="w-full h-full border-0" />
                  )}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
