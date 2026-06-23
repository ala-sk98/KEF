import React from 'react';
import { MetricsData } from '../types/evaluation';
import { Target, BrainCircuit, CheckCircle2, TrendingUp, ShieldCheck, SearchCheck } from 'lucide-react';
import { scoreTextColor } from '../utils/scoreColor';
import { getOverviewRetrievalMetric } from '../utils/overviewRetrievalMetric';

interface KPICardsProps {
  metrics: MetricsData;
}

interface KPICard {
  title: string;
  value: number;
  displayValue: string;
  icon: React.ReactNode;
  description: string;
  variant?: 'default' | 'danger';
}

export const KPICards: React.FC<KPICardsProps> = ({ metrics }) => {
  const { overall_performance, component_metrics } = metrics;
  const groundedness = component_metrics.groundedness_score ?? 0;
  const answerQuality = component_metrics.answer_quality_score ?? 0;
  const retrievalMetric = getOverviewRetrievalMetric(metrics);
  const getColorClass = (score: number) => {
    if (score >= 0.8) return 'text-green-600 bg-green-50 border-green-200';
    if (score >= 0.7) return 'text-yellow-600 bg-yellow-50 border-yellow-200';
    return 'text-red-600 bg-red-50 border-red-200';
  };

  const cards: KPICard[] = [
    {
      title: 'Avg Composite Score',
      value: overall_performance.average_composite_score,
      displayValue: (overall_performance.average_composite_score ?? 0).toFixed(2),
      icon: <Target className="h-5 w-5" />,
      description: 'Overall RAG quality metric',
    },
    {
      title: 'Groundedness',
      value: groundedness / 5,
      displayValue: `${groundedness.toFixed(1)}/5`,
      icon: <BrainCircuit className="h-5 w-5" />,
      description: 'Support from expected answer and context',
    },
    {
      title: 'Answer Quality',
      value: answerQuality / 5,
      displayValue: `${answerQuality.toFixed(1)}/5`,
      icon: <CheckCircle2 className="h-5 w-5" />,
      description: 'Relevance, directness, and completeness',
    },
    ...(retrievalMetric ? [
      {
        title: retrievalMetric.label,
        value: retrievalMetric.value,
        displayValue: `${Math.round(retrievalMetric.value * 100)}%`,
        icon: <SearchCheck className="h-5 w-5" />,
        description: retrievalMetric.description,
      },
    ] : []),
    {
      title: 'Pass Rate (>0.7)',
      value: overall_performance.pass_rates.acceptable_0_7 ?? 0,
      displayValue: `${Math.round((overall_performance.pass_rates.acceptable_0_7 ?? 0) * 100)}%`,
      icon: <TrendingUp className="h-5 w-5" />,
      description: 'Questions scoring acceptable or better',
    },
  ];

  const completenessAvg = overall_performance.average_score_completeness_percent;
  const fullyScored = overall_performance.fully_scored_count;
  if (completenessAvg != null && completenessAvg < 1) {
    const pct = Math.round(completenessAvg * 100);
    cards.push({
      title: 'Score Completeness',
      value: 0,
      displayValue: `${pct}%`,
      icon: <ShieldCheck className="h-5 w-5" />,
      description: fullyScored != null
        ? `${fullyScored} of ${overall_performance.total_questions} rows fully scored; ${100 - pct}% of components were re-normalized away`
        : `${100 - pct}% of expected components missing on average`,
      variant: 'danger',
    });
  }

  const renderCard = (card: KPICard, index: number) => {
    const isDanger = card.variant === 'danger';
    const colorClasses = isDanger
      ? 'text-red-600 bg-red-50 border-red-200'
      : getColorClass(card.value);
    const textColorClass = isDanger ? 'text-red-600' : scoreTextColor(card.value);
    return (
      <div
        key={index}
        className="bg-white overflow-hidden shadow rounded-lg border border-gray-100 transition-all hover:shadow-md"
      >
        <div className="p-5">
          <div className="flex items-center">
            <div className={`flex-shrink-0 p-3 rounded-md border ${colorClasses}`}>
              {card.icon}
            </div>
            <div className="ml-5 w-0 flex-1">
              <dl>
                <dt className="text-sm font-medium text-gray-500 truncate">{card.title}</dt>
                <dd className="flex items-baseline">
                  <div className={`text-2xl font-semibold ${textColorClass}`}>{card.displayValue}</div>
                </dd>
              </dl>
            </div>
          </div>
        </div>
        <div className="bg-gray-50 px-5 py-3 border-t border-gray-100">
          <div className="text-xs text-gray-500">{card.description}</div>
        </div>
      </div>
    );
  };

  return (
    <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 mb-4">
      {cards.map((card, index) => renderCard(card, index))}
    </div>
  );
};
