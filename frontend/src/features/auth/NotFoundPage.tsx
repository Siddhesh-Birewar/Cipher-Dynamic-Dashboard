import { ArrowLeft } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuthSession } from '@/shared/auth';
import { UnavailableState } from '@/shared/components/feedback';
import { PageContainer, PageHeader } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';

export function NotFoundPage() {
  const { status } = useAuthSession();
  const target = status === 'authenticated' ? '/dashboard/admin' : '/login';

  return (
    <PageContainer>
      <PageHeader
        title="Page or Record Not Found"
        subtitle="The requested route or masked resource could not be found."
        breadcrumbs={[{ label: 'Not Found' }]}
        actions={
          <Button variant="secondary" size="sm" asChild>
            <Link to={target}>
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              {status === 'authenticated' ? 'Back to Queue' : 'Back to Sign-In'}
            </Link>
          </Button>
        }
      />
      <UnavailableState
        title="Route or Grievance Unavailable"
        badgeText="404 Not Found"
        reason="Verify the URL path or check whether the record requires specialized clearance."
      />
    </PageContainer>
  );
}
