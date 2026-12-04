import { type ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuthSession } from '@/shared/auth';
import { InformationCard } from '@/shared/components/data-display';
import { LoadingSkeleton } from '@/shared/components/feedback';
import { PageContainer } from '@/shared/components/layout';

export interface ProtectedRouteProps {
  children: ReactNode;
  requiredWorkspace?: string;
}

export function ProtectedRoute({ children, requiredWorkspace }: ProtectedRouteProps) {
  const location = useLocation();
  const { status, user } = useAuthSession();

  if (status === 'loading') {
    return (
      <PageContainer>
        <InformationCard title="Verifying Session">
          <LoadingSkeleton
            lines={4}
            label="Checking authenticated administrator session"
          />
        </InformationCard>
      </PageContainer>
    );
  }

  if (status === 'unauthenticated' || user === null) {
    const returnTo = `${location.pathname}${location.search}`;
    return <Navigate to="/login" state={{ from: returnTo }} replace />;
  }

  if (requiredWorkspace && !user.workspace_ids.includes(requiredWorkspace)) {
    return <Navigate to="/unauthorized" replace />;
  }

  return <>{children}</>;
}
