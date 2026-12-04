import { useState } from 'react';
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
      <TooltipProvider>
        <MemoryRouter initialEntries={['/preview/admin']}>
          <AppRoutes />
        </MemoryRouter>
      </TooltipProvider>,
    );

    expect(
      screen.getByRole('heading', {
        name: /Administrator Queue Overview/i,
      }),
    ).toBeInTheDocument();

    // Collapse desktop sidebar button exists and toggles aria-label
    const collapseBtn = screen.getByRole('button', { name: 'Collapse sidebar' });
    await user.click(collapseBtn);
    expect(screen.getByRole('button', { name: 'Expand sidebar' })).toBeInTheDocument();

    // Navigate from preview row into Individual Case Preview
    const openLinks = screen.getAllByRole('link', { name: /Open Case/i });
    const firstLink = openLinks[0];
    expect(firstLink).toBeDefined();
    if (firstLink) {
      await user.click(firstLink);
    }

    expect(
      screen.getByRole('heading', {
        name: /Case Investigation Preview — CIP-DEMO-2026-0042/i,
      }),
    ).toBeInTheDocument();
  });

  it('renders the isolated /dev/design-system showcase in dev/test mode', async () => {
    render(
      <TooltipProvider>
        <MemoryRouter initialEntries={['/dev/design-system']}>
          <AppRoutes />
        </MemoryRouter>
      </TooltipProvider>,
    );

    expect(
      await screen.findByRole('heading', { name: 'CIPHER Design System Showcase' }),
    ).toBeInTheDocument();
    expect(screen.getByText('Dev-Only · Fictional Demo Data')).toBeInTheDocument();
  });
});
