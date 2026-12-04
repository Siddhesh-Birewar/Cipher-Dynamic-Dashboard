import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import {
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import {
  AIRecommendationCard,
  EvidenceFileCard,
  ProgressIndicator,
  SensitiveDataPlaceholder,
  WorkflowStep,
} from '@/shared/components/grievance';
import { ChartContainer } from '@/shared/components/data-display';

describe('Feedback states & grievance intelligence cards', () => {
  it('renders loading, empty, error (with retry), and unavailable states', async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();

    render(
      <div>
        <LoadingSkeleton lines={2} label="Fetching case header" />
        <EmptyState title="Queue empty" description="No open records found." />
        <ErrorState description="Request timed out" onRetry={onRetry} />
        <UnavailableState
          title="Prediction Service"
          reason="Domain not yet calibrated."
        />
      </div>,
    );

    expect(screen.getByLabelText('Fetching case header')).toHaveAttribute(
      'aria-busy',
      'true',
    );
    expect(screen.getByText('Queue empty')).toBeInTheDocument();
    expect(screen.getByText('Prediction Service')).toBeInTheDocument();
    expect(screen.getByText('Unavailable')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('renders SensitiveDataPlaceholder masked preview and invokes reveal callback', async () => {
    const user = userEvent.setup();
    const onReveal = vi.fn();

    render(
      <SensitiveDataPlaceholder
        fieldLabel="Complainant Phone"
        maskedPreview="+91 ••••• •4821"
        onRequestReveal={onReveal}
      />,
    );

    expect(screen.getByText('+91 ••••• •4821')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Request Authorized View' }));
    expect(onReveal).toHaveBeenCalledTimes(1);
  });

  it('renders evidence, workflow, AI recommendation demo notice, and chart states', () => {
    render(
      <div>
        <EvidenceFileCard
          fileName="restricted_doc.bin"
          mediaType="document"
          sizeLabel="1.2 MB"
          uploadedAt="2026-12-03"
          scanStatus="RESTRICTED"
          restrictedReason="Safeguarding clearance required"
          onPreview={() => undefined}
        />
        <ProgressIndicator label="Stage Completion" completed={2} total={4} />
        <ol>
          <WorkflowStep stepNumber={1} title="Triage" status="active" />
        </ol>
        <AIRecommendationCard
          title="Suggested Next Step"
          suggestion="Confirm UTR reference"
          rationale="Pattern match"
          isDemo
        />
        <ChartContainer
          title="Empty Chart Demo"
          accessibleDescription="No chart records"
          isEmpty
          emptyMessage="Awaiting submissions."
        />
      </div>,
    );

    expect(screen.getByRole('button', { name: 'Preview Evidence' })).toBeDisabled();
    expect(screen.getByRole('progressbar', { name: 'Stage Completion' })).toHaveAttribute(
      'aria-valuenow',
      '50',
    );
    expect(screen.getByText('Demo / Advisory Only')).toBeInTheDocument();
    expect(screen.getByText('Awaiting submissions.')).toBeInTheDocument();
  });
});
