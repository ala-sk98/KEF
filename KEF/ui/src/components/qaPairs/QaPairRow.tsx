import { useState } from 'react';
import { Pencil, Trash2, ChevronDown, ChevronRight, ExternalLink } from 'lucide-react';
import type { QaPair } from '../../types/qaPairs';

interface QaPairRowProps {
  pair: QaPair;
  onEdit: (pair: QaPair) => void;
  onDelete: (index: number) => void;
  readOnly?: boolean;
}

function scoreColorClasses(score: number): string {
  if (score < 0.5) return 'bg-red-100 text-red-800';
  if (score < 0.8) return 'bg-yellow-100 text-yellow-800';
  return 'bg-green-100 text-green-800';
}

function metadataBadges(pair: QaPair): string[] {
  const badges: string[] = [];
  const metadata = pair.metadata ?? {};
  const rowNumber = pair.provenance?.source_row_number ?? metadata.source_row_number;
  const questionType = metadata.question_type;
  const difficulty = metadata.difficulty;

  if (typeof rowNumber === 'number' || (typeof rowNumber === 'string' && rowNumber.trim())) {
    badges.push(`row ${rowNumber}`);
  }
  if (typeof questionType === 'string' && questionType.trim()) {
    badges.push(questionType);
  }
  if (typeof difficulty === 'string' && difficulty.trim()) {
    badges.push(difficulty);
  }
  return badges;
}

function SourceBadge({ source }: { source: string }) {
  const isUrl = source.startsWith('http');
  const content = (
    <>
      <span className="truncate">{source}</span>
      {isUrl && <ExternalLink className="h-3 w-3 flex-shrink-0" />}
    </>
  );
  const classes =
    'inline-flex max-w-full items-center gap-1 rounded bg-cyan-100 px-1.5 py-0.5 text-xs font-medium text-cyan-700 hover:bg-cyan-200';

  if (isUrl) {
    return (
      <a href={source} target="_blank" rel="noopener noreferrer" title={source} className={classes}>
        {content}
      </a>
    );
  }

  return (
    <span title={source} className={classes}>
      {content}
    </span>
  );
}

export function QaPairRow({ pair, onEdit, onDelete, readOnly = false }: QaPairRowProps) {
  const [expanded, setExpanded] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const badges = metadataBadges(pair);

  return (
    <div className="border border-gray-200 rounded-lg bg-white">
      <div className="flex items-start gap-3 p-4">
        <button
          aria-label="Expand"
          className="mt-1 flex-shrink-0 text-gray-400 hover:text-gray-600"
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? (
            <ChevronDown className="h-4 w-4" />
          ) : (
            <ChevronRight className="h-4 w-4" />
          )}
        </button>

        <div className="flex-1 min-w-0">
          <p className={`text-sm font-medium text-gray-900 ${expanded ? '' : 'line-clamp-2'}`}>
            {pair.question}
          </p>
          <p className={`text-sm text-gray-600 mt-1 ${expanded ? '' : 'line-clamp-2'}`}>
            {pair.answer}
          </p>
          <div className="flex flex-wrap items-center gap-1.5 mt-1">
            {pair.category && (
              <span className="inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium bg-gray-100 text-gray-600">
                {pair.category}
              </span>
            )}
            {pair.cluster_topic && (
              <span className="inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium bg-purple-100 text-purple-700">
                {pair.cluster_topic}
              </span>
            )}
            {pair.source_document_id && (
              <span className="inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-700">
                {pair.source_document_id}
              </span>
            )}
            {pair.expected_sources?.map((source, index) => (
              <SourceBadge key={`${source}-${index}`} source={source} />
            ))}
            {badges.map((badge) => (
              <span
                key={badge}
                className="inline-flex items-center rounded bg-gray-100 px-1.5 py-0.5 text-xs font-medium text-gray-600"
              >
                {badge}
              </span>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2 flex-shrink-0">
          {pair.quality_score !== undefined && (
            <span
              data-testid="quality-score"
              className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${scoreColorClasses(pair.quality_score)}`}
            >
              {pair.quality_score}
            </span>
          )}

          {!readOnly && confirmingDelete ? (
            <div className="flex items-center gap-1">
              <button
                aria-label="Confirm delete"
                className="px-2 py-1 text-xs text-white bg-red-600 rounded hover:bg-red-700"
                onClick={() => {
                  onDelete(pair.index);
                  setConfirmingDelete(false);
                }}
              >
                Confirm
              </button>
              <button
                aria-label="Cancel delete"
                className="px-2 py-1 text-xs text-gray-600 bg-gray-100 rounded hover:bg-gray-200"
                onClick={() => setConfirmingDelete(false)}
              >
                Cancel
              </button>
            </div>
          ) : !readOnly ? (
            <>
              <button
                aria-label="Edit"
                className="p-1 text-gray-400 hover:text-blue-600"
                onClick={() => onEdit(pair)}
              >
                <Pencil className="h-4 w-4" />
              </button>
              <button
                aria-label="Delete"
                className="p-1 text-gray-400 hover:text-red-600"
                onClick={() => setConfirmingDelete(true)}
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
