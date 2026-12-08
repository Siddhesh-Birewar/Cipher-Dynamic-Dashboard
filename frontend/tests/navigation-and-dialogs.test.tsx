import { useState, type ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '@/routes/AppRoutes';
import {
  Button,
  ConfirmationDialog,
  Switch,
  TooltipProvider,
} from '@/shared/components/ui';

function TestWrapper({ children }: { children: ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { retry: false } },
      }),
  );
  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>{children}</TooltipProvider>
    </QueryClientProvider>
  );
}

function ConfirmationHarness({ onConfirm }: { onConfirm: () => void }) {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <Button
        onClick={() => {
          setOpen(true);
        }}
      >
        Escalate Case
      </Button>
      <ConfirmationDialog
        open={open}
        onOpenChange={setOpen}
        title="Confirm Escalation"
        description="Escalate this case to supervisor review?"
        confirmLabel="Yes, Escalate"
        onConfirm={onConfirm}
      />
    </div>
  );
}

describe('Shared navigation, dialogs, and keyboard accessibility', () => {
  it('opens and confirms ConfirmationDialog via keyboard and click interactions', async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();

    render(<ConfirmationHarness onConfirm={onConfirm} />);

    const trigger = screen.getByRole('button', { name: 'Escalate Case' });
    trigger.focus();
    expect(trigger).toHaveFocus();
    await user.keyboard('{Enter}');

    expect(screen.getByRole('alertdialog')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Yes, Escalate' }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });

  it('toggles accessible Switch control via keyboard Space', async () => {
    const user = userEvent.setup();
    function SwitchHarness() {
      const [checked, setChecked] = useState(false);
      return (
        <label>
          <Switch aria-label="Mask PII" checked={checked} onCheckedChange={setChecked} />
          <span>Mask PII</span>
        </label>
      );
    }

    render(<SwitchHarness />);
    const toggle = screen.getByRole('switch', { name: 'Mask PII' });
    expect(toggle).toHaveAttribute('aria-checked', 'false');
    toggle.focus();
    await user.keyboard(' ');
    expect(toggle).toHaveAttribute('aria-checked', 'true');
  });

  it('navigates between Administrator Preview and Case Preview in AppShell', async () => {
    const user = userEvent.setup();
    render(
      <TestWrapper>
        <MemoryRouter initialEntries={['/preview/admin']}>
          <AppRoutes />
        </MemoryRouter>
      </TestWrapper>,
    );

    expect(
      await screen.findByRole('heading', {
        name: /Administrator Queue Overview/i,
      }),
    ).toBeInTheDocument();

    const navRail = screen.getByRole('complementary', {
      name: 'Primary navigation rail',
    });
    expect(navRail).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'CIPHER Home' })).toBeInTheDocument();

    const openLinks = screen.getAllByRole('link', { name: /Open Case/i });
    const firstLink = openLinks[0];
    expect(firstLink).toBeDefined();
    if (firstLink) {
      await user.click(firstLink);
    }

    expect(
      await screen.findByRole('heading', {
        name: /Case Investigation Preview — CIP-DEMO-2026-0042/i,
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /All grievances/i })).toBeInTheDocument();
  });

  it('renders the isolated /dev/design-system showcase in dev/test mode', async () => {
    render(
      <TestWrapper>
        <MemoryRouter initialEntries={['/dev/design-system']}>
          <AppRoutes />
        </MemoryRouter>
      </TestWrapper>,
    );

    expect(
      await screen.findByRole('heading', { name: 'CIPHER Design System Showcase' }),
    ).toBeInTheDocument();
    expect(screen.getByText('Dev-Only · Fictional Demo Data')).toBeInTheDocument();
  });
});
