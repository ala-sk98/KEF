import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { EvaluationTable } from '../EvaluationTable';
import type { ResponseData } from '../../types/evaluation';

const makeRow = (overrides: Partial<ResponseData> = {}): ResponseData => ({
  question_id: 'doc_q1',
  document_source: 'fare_rules.pdf',
  category: 'policy',
  data_source: 'CHAIAgent RAG',
  question: 'Can I change my ticket?',
  ground_truth_answer: 'Yes, subject to fare rules.',
  rag_answer: 'Ticket changes depend on fare rules.',
  ai_judge_reasoning: 'Reasonable answer.',
  scores: {
    groundedness_score: 4,
    answer_quality_score: 3.5,
    groundedness_normalized: 0.8,
    answer_quality_normalized: 0.7,
    composite_score: 0.8,
    semantic_similarity: 0.9,
    llm_judge_accuracy: 0.8,
    llm_judge_completeness: 0.7,
    llm_judge_relevance: 0.9,
    llm_judge_clarity: 0.85,
    source_document_recall: 1,
  },
  ...overrides,
});

describe('EvaluationTable', () => {
  test('renders RAG rows with document and score columns', () => {
    render(<EvaluationTable data={[makeRow()]} onRowClick={() => {}} />);

    expect(screen.getByText('Question ID')).toBeInTheDocument();
    expect(screen.getByText('Document')).toBeInTheDocument();
  });

  test('calls onRowClick when a row is selected', async () => {
    const user = userEvent.setup();
    const onRowClick = vi.fn();
    render(<EvaluationTable data={[makeRow()]} onRowClick={onRowClick} />);

    await user.click(screen.getByText('Can I change my ticket?'));

    expect(onRowClick).toHaveBeenCalledWith(expect.objectContaining({ question_id: 'doc_q1' }));
  });
});
