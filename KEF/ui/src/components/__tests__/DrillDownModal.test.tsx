import { render, screen } from '@testing-library/react';
import { DrillDownModal } from '../DrillDownModal';
import type { ResponseData } from '../../types/evaluation';

const row: ResponseData = {
  question_id: 'q1',
  document_source: 'fare_rules.pdf',
  category: 'policy',
  data_source: 'CHAIAgent RAG',
  question: 'Can I change my ticket?',
  ground_truth_answer: 'Yes, subject to fare rules.',
  rag_answer: 'Ticket changes depend on fare rules.',
  expected_sources: ['https://www.aircanada.com/fare-rules'],
  retrieved_context: [
    {
      rank: 1,
      score: 0.92,
      source_url: 'https://www.aircanada.com/fare-rules',
      title: 'Fare Rules',
      content: 'Fare rule context from the retrieved document.',
    },
  ],
  ai_judge_reasoning: 'The answer matches the expected policy at a high level.',
  scores: {
    groundedness_score: 4,
    answer_quality_score: 3.75,
    groundedness_normalized: 0.8,
    answer_quality_normalized: 0.75,
    composite_score: 0.82,
    semantic_similarity: 0.9,
    llm_judge_accuracy: 0.8,
    llm_judge_completeness: 0.75,
    llm_judge_relevance: 0.88,
    llm_judge_clarity: 0.86,
    source_document_recall: 1,
  },
};

describe('DrillDownModal', () => {
  test('renders RAG details and score breakdown', () => {
    render(<DrillDownModal isOpen onClose={() => {}} data={row} />);

    expect(screen.getByText('Evaluation Details')).toBeInTheDocument();
    expect(screen.getByText('Can I change my ticket?')).toBeInTheDocument();
    expect(screen.getByText('Ground Truth Answer')).toBeInTheDocument();
    expect(screen.getByText('CHAIAgent Response')).toBeInTheDocument();
    expect(screen.getByText('Score Breakdown')).toBeInTheDocument();
    expect(screen.getByText('Groundedness (0-5)')).toBeInTheDocument();
    expect(screen.getByText('Answer Quality (0-5)')).toBeInTheDocument();
    expect(screen.queryByText('Accuracy')).not.toBeInTheDocument();
    expect(screen.queryByText('Secondary Judge')).not.toBeInTheDocument();
  });

  test('renders expected sources and retrieved context', () => {
    render(<DrillDownModal isOpen onClose={() => {}} data={row} />);

    expect(screen.getByText('Retrieval Evidence')).toBeInTheDocument();
    expect(screen.getByText('Expected Sources')).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: /aircanada.com\/fare-rules/i })[0]).toHaveAttribute(
      'href',
      'https://www.aircanada.com/fare-rules',
    );
    expect(screen.getByText('Rank 1')).toBeInTheDocument();
    expect(screen.getByText('Score 0.920')).toBeInTheDocument();
    expect(screen.getByText('Fare rule context from the retrieved document.')).toBeInTheDocument();
  });

  test('renders nothing when closed', () => {
    render(<DrillDownModal isOpen={false} onClose={() => {}} data={row} />);

    expect(screen.queryByText('Evaluation Details')).not.toBeInTheDocument();
  });
});
