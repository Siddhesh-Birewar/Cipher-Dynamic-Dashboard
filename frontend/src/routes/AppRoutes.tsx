import { lazy, Suspense } from 'react';
import { LogOut } from 'lucide-react';
import { Link, Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { ProtectedRoute } from '@/features/auth/ProtectedRoute';
import { useAuthSession } from '@/shared/auth';
import { LoadingSkeleton, UnavailableState } from '@/shared/components/feedback';
import {
  AppShell,
  BackendConnectivityBadge,
  PageContainer,
} from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';
import {
  buildSharedNavGroups,
  DEMO_NOTIFICATIONS,
  isDesignShowcaseEnabled,
} from './navigation';

const AdminDashboardPage = lazy(() =>
  import('@/features/admin-dashboard/AdminDashboardPage').then((mod) => ({
    default: mod.AdminDashboardPage,
  })),
);
const AdminPreviewPage = lazy(() =>
  import('@/features/admin-dashboard/AdminPreviewPage').then((mod) => ({
    default: mod.AdminPreviewPage,
  })),
);
const CaseDetailPage = lazy(() =>
  import('@/features/case-dashboard/CaseDetailPage').then((mod) => ({
    default: mod.CaseDetailPage,
  })),
);
const CasePreviewPage = lazy(() =>
  import('@/features/case-dashboard/CasePreviewPage').then((mod) => ({
    default: mod.CasePreviewPage,
  })),
);
const LoginPage = lazy(() =>
  import('@/features/auth/LoginPage').then((mod) => ({
    default: mod.LoginPage,
  })),
);
const UnauthorizedPage = lazy(() =>
  import('@/features/auth/UnauthorizedPage').then((mod) => ({
    default: mod.UnauthorizedPage,
  })),
);
const NotFoundPage = lazy(() =>
  import('@/features/auth/NotFoundPage').then((mod) => ({
    default: mod.NotFoundPage,
  })),
);

function RouteLoadingFallback() {
  return (
    <PageContainer>
      <LoadingSkeleton lines={5} label="Loading workspace view" />
    </PageContainer>
  );
}

// Statically gated behind import.meta.env.DEV so production builds omit the dev showcase chunk.
const DevDesignSystemShowcasePage = import.meta.env.DEV
  ? lazy(() =>
      import('@/features/design-system/DesignSystemShowcasePage').then((mod) => ({
        default: mod.DesignSystemShowcasePage,
      })),
    )
  : null;

function RestrictedDevRouteNotice() {
  return (
    <PageContainer>
      <UnavailableState
        title="Development Route Disabled"
        badgeText="Production Build"
        reason="The /dev/design-system showcase is excluded from production builds."
      />
    </PageContainer>
  );
}

export function AppRoutes() {
  const navigate = useNavigate();
  const { status, user, isProviderMounted, logout } = useAuthSession();
  const showcaseEnabled = isDesignShowcaseEnabled();
  const isAuthenticated = status === 'authenticated' && user !== null;
  const navGroups = buildSharedNavGroups(showcaseEnabled, isAuthenticated);

  const headerRightSlot = (
    <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
      <BackendConnectivityBadge />
      {isAuthenticated ? (
        <Button
          variant="ghost"
          size="sm"
          aria-label="Sign Out"
          onClick={() => {
            void navigate('/login', { replace: true, state: null });
            void logout();
          }}
        >
          <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
          <span className="hidden sm:inline">Sign Out</span>
        </Button>
      ) : isProviderMounted && showcaseEnabled ? (
        <Button variant="secondary" size="sm" asChild>
          <Link to="/login">Sign In</Link>
        </Button>
      ) : null}
    </div>
  );

  return (
    <AppShell
      navGroups={navGroups}
      workspaceLabel={
        isAuthenticated ? user.department_name : 'CIPHER Multi-Domain Command Shell'
      }
      environmentTag={showcaseEnabled ? 'Dev Auth · Fictional' : 'Production Build'}
      notifications={DEMO_NOTIFICATIONS}
      officerName={user ? user.display_name : 'Not Signed In'}
      roleLabel={user ? user.role_label : 'Guest Session'}
      departmentLabel={user ? user.department_id : 'Sign In Required'}
      headerRightSlot={headerRightSlot}
      footerNote="CIPHER v0.1.0 · Shared Foundation"
    >
      <Suspense fallback={<RouteLoadingFallback />}>
        <Routes>
          <Route
            path="/"
            element={
              isProviderMounted ? (
                <Navigate to="/dashboard/admin" replace />
              ) : (
                <Navigate
                  to={showcaseEnabled ? '/dev/design-system' : '/preview/admin'}
                  replace
                />
              )
            }
          />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/unauthorized" element={<UnauthorizedPage />} />
          <Route
            path="/dashboard/admin"
            element={
              <ProtectedRoute>
                <AdminDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/dashboard/cases/:grievanceId"
            element={
              <ProtectedRoute>
                <CaseDetailPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/dev/design-system"
            element={
              DevDesignSystemShowcasePage ? (
                <Suspense
                  fallback={
                    <PageContainer>
                      <LoadingSkeleton lines={4} label="Loading design showcase" />
                    </PageContainer>
                  }
                >
                  <DevDesignSystemShowcasePage />
                </Suspense>
              ) : (
                <RestrictedDevRouteNotice />
              )
            }
          />
          <Route path="/preview/admin" element={<AdminPreviewPage />} />
          <Route path="/preview/case/:caseId" element={<CasePreviewPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
    </AppShell>
  );
}
