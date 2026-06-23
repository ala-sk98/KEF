import { BrowserRouter } from 'react-router-dom';
import { AppRoutes } from './pages/AppRoutes';
import { ErrorBoundary } from './components/ErrorBoundary';

export function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter basename={import.meta.env.BASE_URL.replace(/\/$/, '')}>
        <AppRoutes />
      </BrowserRouter>
    </ErrorBoundary>
  );
}
