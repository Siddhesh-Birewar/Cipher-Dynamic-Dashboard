import { ArrowLeft, ShieldX } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuthSession } from '@/shared/auth';
import { ErrorState } from '@/shared/components/feedback';
import { PageContainer, PageHeader } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';

export function UnauthorizedPage() {
  const { user } = useAuthSession();

  return (
    <PageContainer>
      <PageHeader
        title="Access Denied"
        subtitle="Server authorization policy blocked access to the requested resource."
        breadcrumbs={[{ label: 'Authorization' }]}
        badge={
          <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] px-2 py-0.5 text-xs font-semibold text-[var(--cipher-critical)]">
            <ShieldX className="h-3.5 w-3.5" aria-hidden="true" />
            403 · Unauthorized
          </span>
        }
        actions={
          <Button variant="secondary" size="sm" asChild>
            <Link to={user ? '/dashboard/admin' : '/login'}>
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              {user ? 'Return to Authorized Queue' : 'Go to Sign-In'}
            </Link>
          </Button>
        }
      />
      <ErrorState
        title="You are not authorized for this resource"
        description={
          user
            ? `Active persona ${user.persona_id} (${user.role_label}) lacks domain, jurisdiction, or restricted clearance for this view.`
            : 'Please sign in with an authorized administrator persona.'
        }
      />
    </PageContainer>
  );
}
