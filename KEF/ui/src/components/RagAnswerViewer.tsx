import React, { useState } from 'react';
import { ChevronDown, ChevronRight, Database } from 'lucide-react';

interface KnowledgeChunk {
  knowledge: {
    embedding_text: string;
    data?: Record<string, unknown>;
    vector_representation?: unknown;
    tags?: unknown;
  };
  cosine_score: number | null;
}

function getChunkPreview(embeddingText: string): string {
  const lines = embeddingText.split('\n').map((l) => l.trim()).filter((l) => l.length > 0);
  return lines[0] ?? '(empty chunk)';
}

function getScoreColor(score: number | null): string {
  if (score === null) return 'text-gray-400';
  if (score >= 0.85) return 'text-green-600';
  if (score >= 0.75) return 'text-yellow-600';
  return 'text-red-500';
}

interface ChunkAccordionProps {
  chunk: KnowledgeChunk;
  index: number;
}

const ChunkAccordion: React.FC<ChunkAccordionProps> = ({ chunk, index }) => {
  const [open, setOpen] = useState(false);
  const preview = getChunkPreview(chunk.knowledge.embedding_text);
  const scoreColor = getScoreColor(chunk.cosine_score);

  return (
    <div className="border border-gray-200 rounded-md overflow-hidden">
      <button
        type="button"
        className="w-full flex items-center gap-2 px-3 py-2 bg-gray-50 hover:bg-gray-100 transition-colors text-left"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
      >
        {open ? (
          <ChevronDown className="h-4 w-4 flex-shrink-0 text-gray-500" />
        ) : (
          <ChevronRight className="h-4 w-4 flex-shrink-0 text-gray-500" />
        )}
        <span className="flex-1 text-sm font-medium text-gray-700 truncate">
          <span className="text-gray-400 font-normal mr-2">#{index + 1}</span>
          {preview}
        </span>
        {chunk.cosine_score !== null && (
          <span className={`text-xs font-semibold flex-shrink-0 ${scoreColor}`}>
            {chunk.cosine_score.toFixed(3)}
          </span>
        )}
      </button>

      {open && (
        <div className="px-3 py-3 bg-white border-t border-gray-100 space-y-3">
          <p className="text-sm text-gray-800 whitespace-pre-wrap break-words leading-relaxed">
            {chunk.knowledge.embedding_text}
          </p>
          {chunk.knowledge.data && Object.keys(chunk.knowledge.data).length > 0 && (
            <div className="text-xs text-gray-500 border-t border-gray-100 pt-2 space-y-1">
              {Object.entries(chunk.knowledge.data).map(([key, value]) => {
                if (value === null || value === undefined) return null;
                const display = Array.isArray(value) ? (value as string[]).join(', ') : String(value);
                if (!display) return null;
                return (
                  <div key={key} className="flex gap-1">
                    <span className="font-medium text-gray-600 min-w-[8rem]">{key}:</span>
                    <span className="text-gray-500 break-words">{display}</span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

interface RagAnswerViewerProps {
  ragAnswer: string;
}

export const RagAnswerViewer: React.FC<RagAnswerViewerProps> = ({ ragAnswer }) => {
  let chunks: KnowledgeChunk[] | null = null;

  try {
    const parsed = JSON.parse(ragAnswer);
    if (Array.isArray(parsed) && parsed.length > 0 && parsed[0]?.knowledge?.embedding_text !== undefined) {
      chunks = parsed as KnowledgeChunk[];
    }
  } catch {
    // fall through to plain text rendering
  }

  if (!chunks) {
    return <p className="text-gray-800 whitespace-pre-wrap break-words">{ragAnswer}</p>;
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-1.5 text-xs text-gray-500 mb-1">
        <Database className="h-3.5 w-3.5" />
        <span>{chunks.length} chunk{chunks.length !== 1 ? 's' : ''} retrieved</span>
        {chunks.some((c) => c.cosine_score !== null) && (
          <span className="ml-2 text-gray-400">· Score shown on right</span>
        )}
      </div>
      {chunks.map((chunk, i) => (
        <ChunkAccordion key={i} chunk={chunk} index={i} />
      ))}
    </div>
  );
};
