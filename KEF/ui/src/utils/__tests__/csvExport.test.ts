import { exportToCSV } from '../csvExport';
import type { ResponseData } from '../../types/evaluation';

const row: ResponseData = {
  question_id: 'q1',
  document_source: 'fare_rules.pdf',
  category: 'policy',
  data_source: 'CHAIAgent RAG',
  question: 'Can I change my ticket?',
  ground_truth_answer: 'Yes.',
  rag_answer: 'Yes, subject to fare rules.',
  ai_judge_reasoning: 'Good match.',
  scores: {
    groundedness_score: 4,
    answer_quality_score: 3.5,
    groundedness_normalized: 0.8,
    answer_quality_normalized: 0.7,
    composite_score: 0.8,
    semantic_similarity: 0.9,
    llm_judge_accuracy: 0.8,
    llm_judge_completeness: 0.7,
    llm_judge_relevance: 0.85,
    llm_judge_clarity: 0.9,
    source_document_recall: 1,
  },
};

describe('exportToCSV', () => {
  const createObjectURL = vi.fn<(object: Blob | MediaSource) => string>(() => 'blob:test');
  const revokeObjectURL = vi.fn();

  beforeEach(() => {
    vi.stubGlobal('URL', { createObjectURL, revokeObjectURL });
    HTMLAnchorElement.prototype.click = vi.fn();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });

  test('exports RAG score columns', async () => {
    exportToCSV([row], 'rag.csv');

    expect(createObjectURL).toHaveBeenCalledTimes(1);
    const blob = createObjectURL.mock.calls[0]![0] as Blob;
    const text = await blob.text();
    expect(text).toContain('"CHAIAgent Response"');
    expect(text).toContain('"Composite Score"');
    expect(text).toContain('"Groundedness Score (0-5)"');
    expect(text).toContain('"Answer Quality Score (0-5)"');
    expect(text).not.toContain('"Semantic Similarity"');
    expect(text).toContain('"0.8"');
  });
});
