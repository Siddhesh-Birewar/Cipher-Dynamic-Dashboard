import { lazy, Suspense } from 'react';
import { ArrowLeft, LogOut } from 'lucide-react';
import {
  Link,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from 'react-router-dom';
import { ProtectedRoute } from '@/features/auth/ProtectedRoute';
import { sanitizeAdminReturnToPath } from '@/shared/api';
import { useAuthSession } from '@/shared/auth';
import { LoadingSkeleton, UnavailableState } from '@/shared/components/feedback';
import {
  AppShell,
  BackendConnectivityBadge,
  PageContainer,
} from '@/shared/components/layout';
import {
  Button,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '@/shared/components/ui';
import {
  buildDevToolsNavItems,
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
  const location = useLocation();
  const { status, user, isProviderMounted, logout } = useAuthSession();
  const showcaseEnabled = isDesignShowcaseEnabled();
  const isAuthenticated = status === 'authenticated' && user !== null;
  const navGroups = buildSharedNavGroups(showcaseEnabled, isAuthenticated);
  const devToolsItems = buildDevToolsNavItems(showcaseEnabled);

  const isLoginRoute = location.pathname === '/login';
  const isPreviewRoute = location.pathname.startsWith('/preview/');
  const isCaseRoute =
    location.pathname.startsWith('/dashboard/cases/') ||
    location.pathname.startsWith('/preview/case/');

  const handleSignOut = () => {
    void navigate('/login', { replace: true, state: { signedOut: true } });
    void logout();
  };

  const returnToTarget = isPreviewRoute
    ? '/preview/admin'
    : sanitizeAdminReturnToPath(
        typeof location.state === 'object' &&
          location.state !== null &&
          'returnTo' in location.state
          ? (location.state as { returnTo?: unknown }).returnTo
          : undefined,
      );

  const topLeftSlot = isCaseRoute ? (
    <div className="flex min-w-0 items-center gap-3">
      <Link
        to={returnToTarget}
        aria-label="All grievances · Back to Queue"
        className="inline-flex min-h-11 items-center gap-1.5 text-sm font-medium text-[var(--cipher-brass-link)] transition-opacity hover:opacity-80 focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)]"
      >
        <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>All grievances</span>
      </Link>
      {isAuthenticated ? (
        <span className="hidden truncate border-l border-[var(--cipher-editorial-line)] pl-3 text-xs text-[var(--cipher-text-secondary)] md:inline">
          {user.department_name}
        </span>
      ) : null}
    </div>
  ) : undefined;

  const headerRightSlot = (
    <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
      <BackendConnectivityBadge hideWhenHealthy />
      {!isAuthenticated && isProviderMounted && showcaseEnabled && !isLoginRoute ? (
        <Button variant="secondary" size="sm" asChild>
          <Link to="/login">Sign In</Link>
        </Button>
      ) : null}
    </div>
  );

  const railFooterSlot = isAuthenticated ? (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          aria-label="Sign Out"
          onClick={handleSignOut}
          className="inline-flex h-11 w-11 cursor-pointer items-center justify-center rounded-[var(--cipher-radius-sm)] text-[var(--cipher-rail-text)] transition-colors hover:bg-[var(--cipher-rail-active-bg)] hover:text-[var(--cipher-text-inverse)] focus-visible:outline-2 focus-visible:outline-[var(--cipher-rail-active-icon)]"
        >
          <LogOut className="h-4 w-4" aria-hidden="true" />
          <span className="sr-only">Sign Out</span>
        </button>
      </TooltipTrigger>
      <TooltipContent side="right">Sign Out</TooltipContent>
    </Tooltip>
  ) : null;

  const profileExtraActions = (
    <>
      {devToolsItems.length > 0 ? (
        <>
          <DropdownMenuSeparator />
          <DropdownMenuLabel>Dev Tools</DropdownMenuLabel>
          {devToolsItems.map((item) => (
            <DropdownMenuItem key={item.id} asChild>
              <Link to={item.to}>
                <span aria-hidden="true">{item.icon}</span>
                <span>{item.label}</span>
              </Link>
            </DropdownMenuItem>
          ))}
        </>
      ) : null}
      {isAuthenticated ? (
        <>
          <DropdownMenuSeparator />
          <DropdownMenuItem onSelect={handleSignOut}>
            <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Sign Out</span>
          </DropdownMenuItem>
        </>
      ) : null}
    </>
  );

  return (
    <AppShell
      navGroups={navGroups}
      workspaceLabel={isAuthenticated ? user.department_name : 'CIPHER Grievance Command'}
      environmentTag={showcaseEnabled ? 'Dev Auth · Fictional' : undefined}
      notifications={DEMO_NOTIFICATIONS}
      officerName={user ? user.display_name : 'Not Signed In'}
      roleLabel={user ? user.role_label : 'Guest Session'}
      departmentLabel={user ? user.department_id : 'Sign In Required'}
      headerRightSlot={headerRightSlot}
      topLeftSlot={topLeftSlot}
      railFooterSlot={railFooterSlot}
      profileExtraActions={profileExtraActions}
      homeTo={isAuthenticated ? '/dashboard/admin' : '/preview/admin'}
      hideChrome={isLoginRoute && !isAuthenticated}
      footerNote="CIPHER Institutional Grievance Workspace"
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
