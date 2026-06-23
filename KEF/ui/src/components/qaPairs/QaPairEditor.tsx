import { useState } from 'react';
import type { QaPair } from '../../types/qaPairs';

interface QaPairEditorProps {
  pair?: QaPair;
  onSave: (data: { question: string; answer: string }) => void;
  onCancel: () => void;
}

export function QaPairEditor({ pair, onSave, onCancel }: QaPairEditorProps) {
  const [question, setQuestion] = useState(pair?.question ?? '');
  const [answer, setAnswer] = useState(pair?.answer ?? '');

  const canSave = question.trim().length > 0 && answer.trim().length > 0;

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSave) return;
    onSave({ question: question.trim(), answer: answer.trim() });
  }

  return (
    <form onSubmit={handleSubmit} className="border border-gray-200 rounded-lg bg-white p-4 space-y-4">
      <div>
        <label htmlFor="qa-question" className="block text-sm font-medium text-gray-700 mb-1">
          Question
        </label>
        <textarea
          id="qa-question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          rows={3}
          className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          placeholder="Enter the question..."
        />
      </div>
      <div>
        <label htmlFor="qa-answer" className="block text-sm font-medium text-gray-700 mb-1">
          Answer
        </label>
        <textarea
          id="qa-answer"
          value={answer}
          onChange={(e) => setAnswer(e.target.value)}
          rows={3}
          className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          placeholder="Enter the answer..."
        />
      </div>
      <div className="flex justify-end gap-2">
        <button
          type="button"
          onClick={onCancel}
          className="px-4 py-2 text-sm text-gray-700 bg-gray-100 rounded-md hover:bg-gray-200"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={!canSave}
          className="px-4 py-2 text-sm text-white bg-blue-600 rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Save
        </button>
      </div>
    </form>
  );
}
