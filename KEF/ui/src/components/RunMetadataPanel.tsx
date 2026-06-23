import { useState } from 'react';
import { ChevronDown, ChevronRight, Info } from 'lucide-react';
import type { RunMetadata } from '../types/evaluation';

interface RunMetadataPanelProps {
  metadata?: RunMetadata;
}

export function RunMetadataPanel({ metadata }: RunMetadataPanelProps) {
  const [open, setOpen] = useState(false);

  const hasMetadata =
    !!metadata &&
    (metadata.llm_judge_model_name ||
      metadata.llm_judge_model_version ||
      metadata.prompt_hash ||
      (metadata.config_snapshot && Object.keys(metadata.config_snapshot).length > 0));

  if (!hasMetadata) {
    return null;
  }

  const panelId = 'run-metadata-panel-content';

  return (
    <div className="mb-8 bg-white shadow rounded-lg border border-gray-100">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-controls={panelId}
        className="w-full flex items-center justify-between px-5 py-3 text-left"
      >
        <div className="flex items-center gap-2">
          <Info className="h-4 w-4 text-gray-500" />
          <span className="text-sm font-medium text-gray-700">Run Metadata & Reproducibility</span>
        </div>
        {open ? (
          <ChevronDown className="h-4 w-4 text-gray-500" />
        ) : (
          <ChevronRight className="h-4 w-4 text-gray-500" />
        )}
      </button>

      {open && (
        <div id={panelId} className="border-t border-gray-100 px-5 py-4 space-y-4">
          {hasMetadata && metadata && (
            <div>
              <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2">
                Judge Configuration
              </h3>
              <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-2 text-sm">
                {metadata.llm_judge_model_name && (
                  <div>
                    <dt className="text-gray-500">Primary judge model</dt>
                    <dd className="text-gray-900 font-mono text-xs">
                      {metadata.llm_judge_model_name}
                      {metadata.llm_judge_model_version ? ` @ ${metadata.llm_judge_model_version}` : ''}
                    </dd>
                  </div>
                )}
                {metadata.prompt_hash && (
                  <div>
                    <dt className="text-gray-500">Prompt hash</dt>
                    <dd className="text-gray-900 font-mono text-xs break-all">
                      {metadata.prompt_hash}
                    </dd>
                  </div>
                )}
              </dl>
            </div>
          )}

          {metadata?.config_snapshot && Object.keys(metadata.config_snapshot).length > 0 && (
            <div>
              <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2">
                Config Snapshot
              </h3>
              <pre className="bg-gray-50 border border-gray-200 rounded p-3 text-xs text-gray-800 overflow-x-auto">
                {JSON.stringify(metadata.config_snapshot, null, 2)}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
