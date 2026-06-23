import { Link } from 'react-router-dom';

export function NotFoundPage() {
  return (
    <div className="flex flex-col items-center justify-center py-24">
      <h1 className="text-4xl font-bold text-gray-800 mb-4">404</h1>
      <p className="text-gray-600 mb-6">The page you are looking for does not exist.</p>
      <Link
        to="/evaluations"
        className="text-blue-600 hover:text-blue-800 underline"
      >
        Back to Evaluations
      </Link>
    </div>
  );
}
