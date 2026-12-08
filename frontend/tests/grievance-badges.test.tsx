import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import {
  DomainBadge,
  EmergencyIndicator,
  PredictionAvailabilityIndicator,
  PriorityBadge,
  SLAIndicator,
  SeverityBadge,
  StatusBadge,
} from '@/shared/components/grievance';

describe('Grievance semantic badges & safe fallbacks', () => {
  it('renders known priority badges with explicit text and accessible aria-label', () => {
    render(
      <div>
        <PriorityBadge priority="CRITICAL" />
        <PriorityBadge priority="HIGH" />
        <PriorityBadge priority="MEDIUM" />
        <PriorityBadge priority="LOW" />
        <PriorityBadge priority="P1" />
        <PriorityBadge priority="P2" />
        <PriorityBadge priority="P3" />
        <PriorityBadge priority="P4" />
        <SeverityBadge severity="MEDIUM" />
      </div>,
    );

    expect(screen.getByLabelText('Priority: Critical Priority')).toHaveTextContent(
      'Critical',
    );
    expect(screen.getByLabelText('Priority: High Priority')).toHaveTextContent('High');
    expect(screen.getByLabelText('Priority: Medium Priority')).toHaveTextContent(
      'Medium',
    );
    expect(screen.getByLabelText('Priority: Low Priority')).toHaveTextContent('Low');
    expect(screen.getByLabelText('Priority: P1 · Critical Priority')).toHaveTextContent(
      'P1',
    );
    expect(screen.getByLabelText('Priority: P2 · High Priority')).toHaveTextContent('P2');
    expect(screen.getByLabelText('Priority: P3 · Medium Priority')).toHaveTextContent(
      'P3',
    );
    expect(screen.getByLabelText('Priority: P4 · Low Priority')).toHaveTextContent('P4');
    expect(screen.getByLabelText('Severity: Moderate Severity')).toHaveTextContent(
      'Medium',
    );
  });

  it('renders a safe generic fallback for unknown priority, status, and domain values', () => {
    render(
      <div>
        <PriorityBadge priority="CUSTOM_URGENCY_99" />
        <StatusBadge status="LEGACY_TRANSIT_STATE" />
        <StatusBadge status={null} />
        <DomainBadge domain="MUNICIPAL_WATER_SUPPLY" />
      </div>,
    );

    const unknownPriority = screen.getByLabelText(
      'Priority: Custom Urgency 99 (unrecognized fallback)',
    );
    expect(unknownPriority).toHaveAttribute('data-fallback', 'true');
    expect(unknownPriority).toHaveTextContent('Custom Urgency 99');

    const unknownStatus = screen.getByLabelText(
      'Status: Legacy Transit State (unrecognized fallback)',
    );
    expect(unknownStatus).toHaveAttribute('data-fallback', 'true');
    expect(unknownStatus).toHaveTextContent('Legacy Transit State (Unrecognized)');

    const nullStatus = screen.getByLabelText(
      'Status: Unknown Status (unrecognized fallback)',
    );
    expect(nullStatus).toHaveAttribute('data-fallback', 'true');

    const customDomain = screen.getByLabelText(
      'Domain: Municipal Water Supply (generic fallback)',
    );
    expect(customDomain).toHaveAttribute('data-fallback', 'true');
  });

  it('pairs text with visual indicators for emergency, SLA, and prediction availability', () => {
    render(
      <div>
        <EmergencyIndicator active={false} showStandard={false} />
        <EmergencyIndicator active={false} />
        <EmergencyIndicator active label="Immediate Threat" />
        <SLAIndicator state="BREACHED" remainingLabel="-2h" />
        <SLAIndicator state="COMPLETED" remainingLabel="Closed within target" />
        <SLAIndicator state="UNAVAILABLE" />
        <PredictionAvailabilityIndicator availability="UNAVAILABLE" />
      </div>,
    );

    expect(screen.getAllByText('Standard')).toHaveLength(1);
    expect(screen.getByLabelText('Emergency alert: Immediate Threat')).toHaveTextContent(
      'Immediate Threat',
    );
    expect(screen.getByLabelText('SLA status: SLA Breached')).toHaveTextContent(
      'Breached· -2h',
    );
    expect(screen.getByLabelText('SLA status: SLA Completed')).toHaveTextContent(
      'Completed· Closed within target',
    );
    expect(screen.getByLabelText('SLA status: SLA Unavailable')).toHaveTextContent(
      'Unavailable',
    );
    expect(
      screen.getByLabelText('Prediction availability: Prediction Unavailable'),
    ).toHaveTextContent('Prediction Unavailable');
  });
});
