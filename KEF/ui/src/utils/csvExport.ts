import { ResponseData } from '../types/evaluation';

const FORMULA_INJECTION_PREFIXES = new Set(['=', '+', '-', '@', '\t', '\r']);

/** RFC 4180 quoting plus CWE-1236 neutralization of formula-injection prefixes. */
function csvField(value: unknown): string {
  let str = String(value ?? '');
  if (str.length > 0 && FORMULA_INJECTION_PREFIXES.has(str[0])) {
    str = "'" + str;
  }
  return `"${str.replace(/"/g, '""')}"`;
}

export const exportToCSV = (
data: ResponseData[],
filename: string = 'evaluation_export.csv') =>
{
  if (!data || !data.length) {
    return;
  }

  // Define headers
  const headers = [
  'Question ID',
  'Document Source',
  'Category',
  'Question',
  'Ground Truth Answer',
  'CHAIAgent Response',
  'AI Judge Reasoning',
  'Composite Score',
  'Groundedness Score (0-5)',
  'Answer Quality Score (0-5)',
  'Groundedness Normalized',
  'Answer Quality Normalized',
  'Source Document Recall'];


  // Map data to rows — quote ALL fields per RFC 4180
  const rows = data.map((row) => [
  row.question_id,
  row.document_source,
  row.category,
  row.question,
  row.ground_truth_answer,
  row.rag_answer,
  row.ai_judge_reasoning,
  row.scores.composite_score,
  row.scores.groundedness_score ?? '',
  row.scores.answer_quality_score ?? '',
  row.scores.groundedness_normalized ?? '',
  row.scores.answer_quality_normalized ?? '',
  row.scores.source_document_recall ?? '']
  );

  // Combine headers and rows
  const csvContent = [
  headers.map(csvField).join(','),
  ...rows.map((row) => row.map(csvField).join(','))].
  join('\n');

  // Create a Blob and trigger download
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.setAttribute('href', url);
  link.setAttribute('download', filename);
  link.style.visibility = 'hidden';
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
};
