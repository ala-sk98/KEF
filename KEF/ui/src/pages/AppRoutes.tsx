import { Routes, Route, Navigate } from 'react-router-dom';
import { DashboardLayout } from '../components/DashboardLayout';
import { EvaluationListPage } from './EvaluationListPage';
import { EvaluationDetailPage } from './EvaluationDetailPage';
import { DocumentsPage } from './DocumentsPage';
import { JobsPage } from './JobsPage';
import { JobDetailPage } from './JobDetailPage';
import { QAPairsPage } from './QaPairsPage';
import { RagPlaygroundPage } from './RagPlaygroundPage';
import { ConfigPage } from './ConfigPage';
import { NotFoundPage } from './NotFoundPage';

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<DashboardLayout />}>
        <Route path="/" element={<Navigate to="/evaluations" replace />} />
        <Route path="/evaluations" element={<EvaluationListPage />} />
        <Route path="/evaluations/:id" element={<EvaluationDetailPage />} />
        <Route path="/rag" element={<RagPlaygroundPage />} />
        <Route path="/jobs" element={<JobsPage />} />
        <Route path="/jobs/:id" element={<JobDetailPage />} />
        <Route path="/documents" element={<DocumentsPage />} />
        <Route path="/qa-pairs" element={<QAPairsPage />} />
        <Route path="/config" element={<ConfigPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
