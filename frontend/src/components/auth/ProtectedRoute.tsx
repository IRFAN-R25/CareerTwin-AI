import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '@/app/useAuth';
import { LoadingState } from '@/components/ui/StatusStates';

export function ProtectedRoute() {
  const { status, session } = useAuth();
  const location = useLocation();

  if (status === 'loading') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
        <LoadingState label="Verifying authenticated session..." />
      </div>
    );
  }

  if (status !== 'authenticated' || !session) {
    return <Navigate to="/auth/sign-in" state={{ from: location.pathname }} replace />;
  }

  // Keying by userId ensures React component state resets cleanly when switching accounts.
  return <Outlet key={session.user.userId} />;
}
