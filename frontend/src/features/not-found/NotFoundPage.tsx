import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/Button';

export function NotFoundPage() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center px-4 text-center">
      <p className="font-mono text-xs font-semibold uppercase tracking-wider text-royal-600">404</p>
      <h1 className="mt-2 text-2xl font-bold text-navy-900">Page not found</h1>
      <p className="mt-1 max-w-md text-sm text-slate-600">
        The requested route does not exist in CareerTwin AI.
      </p>
      <div className="mt-6 flex gap-3">
        <Link to="/">
          <Button variant="primary" size="sm">
            Back to Home
          </Button>
        </Link>
        <Link to="/dashboard">
          <Button variant="outline" size="sm">
            Open Dashboard
          </Button>
        </Link>
      </div>
    </div>
  );
}
