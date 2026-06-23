import React from 'react';
import { MetricsData } from '../types/evaluation';
import {
  PieChart,
  Pie,
  Cell,
  Tooltip as RechartsTooltip,
  ResponsiveContainer,
  Legend,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid } from
'recharts';
import { scoreTextColor } from '../utils/scoreColor';
import { getOverviewRetrievalMetric } from '../utils/overviewRetrievalMetric';

// Tailwind utility → hex map so recharts Cells can mirror the shared helper.
const SCORE_HEX: Record<string, string> = {
  'text-green-600': '#10b981',
  'text-yellow-600': '#fbbf24',
  'text-red-600': '#ef4444',
  'text-gray-600': '#9ca3af'
};

function scoreBarFill(score: number | null | undefined): string {
  return SCORE_HEX[scoreTextColor(score)] ?? SCORE_HEX['text-gray-600'];
}
interface ChartsProps {
  metrics: MetricsData;
}
export const Charts: React.FC<ChartsProps> = ({ metrics }) => {
  const { score_distribution, component_metrics } = metrics;
  const retrievalMetric = getOverviewRetrievalMetric(metrics);
  const groundedness =
    component_metrics.groundedness_normalized || component_metrics.groundedness_score / 5;
  const answerQuality =
    component_metrics.answer_quality_normalized || component_metrics.answer_quality_score / 5;
  // Prepare data for Pie Chart
  const pieData = [
  {
    name: 'Excellent (≥0.9)',
    value: score_distribution.excellent,
    color: '#10b981'
  },
  {
    name: 'Good (0.8-0.9)',
    value: score_distribution.good,
    color: '#34d399'
  },
  {
    name: 'Acceptable (0.7-0.8)',
    value: score_distribution.acceptable,
    color: '#fbbf24'
  },
  {
    name: 'Poor (0.5-0.7)',
    value: score_distribution.poor,
    color: '#f87171'
  },
  {
    name: 'Failing (<0.5)',
    value: score_distribution.failing,
    color: '#ef4444'
  } // red-500
  ];
  // Prepare data for Bar Chart
  const barData = [
    {
      name: 'Groundedness',
      score: groundedness
    },
    {
      name: 'Answer Quality',
      score: answerQuality
    },
    ...(retrievalMetric ? [
      {
        name: retrievalMetric.label,
        score: retrievalMetric.value
      }
    ] : [])
  ];

  const CustomTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-white p-3 border border-gray-200 shadow-lg rounded-md text-sm">
          <p className="font-medium text-gray-900">{payload[0].name}</p>
          <p className="text-gray-600">
            Score:{' '}
            <span className="font-semibold">{(payload[0].value ?? 0).toFixed(3)}</span>
          </p>
        </div>);

    }
    return null;
  };
  const PieTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-white p-3 border border-gray-200 shadow-lg rounded-md text-sm">
          <p className="font-medium text-gray-900">{payload[0].name}</p>
          <p className="text-gray-600">
            Count: <span className="font-semibold">{payload[0].value}</span>
          </p>
        </div>);

    }
    return null;
  };
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-8">
      {/* Score Distribution Chart */}
      <div className="bg-white p-6 rounded-lg shadow border border-gray-100">
        <h3 className="text-lg font-medium text-gray-900 mb-4">
          Score Distribution
        </h3>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={pieData}
                cx="50%"
                cy="50%"
                innerRadius={60}
                outerRadius={100}
                paddingAngle={2}
                dataKey="value">

                {pieData.map((entry, index) =>
                <Cell key={`cell-${index}`} fill={entry.color} />
                )}
              </Pie>
              <RechartsTooltip content={<PieTooltip />} />
              <Legend verticalAlign="bottom" height={36} />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Component Metrics Chart */}
      <div className="bg-white p-6 rounded-lg shadow border border-gray-100">
        <h3 className="text-lg font-medium text-gray-900 mb-4">
          Component Average Scores
        </h3>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={barData}
              margin={{
                top: 20,
                right: 30,
                left: 0,
                bottom: 20
              }}>

              <CartesianGrid
                strokeDasharray="3 3"
                vertical={false}
                stroke="#e5e7eb" />

              <XAxis
                dataKey="name"
                axisLine={false}
                tickLine={false}
                tick={{
                  fill: '#6b7280',
                  fontSize: 12
                }}
                dy={10} />

              <YAxis
                domain={[0, 1]}
                axisLine={false}
                tickLine={false}
                tick={{
                  fill: '#6b7280',
                  fontSize: 12
                }} />

              <RechartsTooltip
                content={<CustomTooltip />}
                cursor={{
                  fill: '#f3f4f6'
                }} />

              <Bar
                dataKey="score"
                fill="#3b82f6"
                radius={[4, 4, 0, 0]}
                barSize={40}>

                {barData.map((entry, index) =>
                <Cell
                  key={`cell-${index}`}
                  fill={scoreBarFill(entry.score)} />

                )}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>);

};
