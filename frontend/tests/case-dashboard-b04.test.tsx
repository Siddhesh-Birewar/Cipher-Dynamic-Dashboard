import axe from 'axe-core';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { LocationIntelligencePanel } from '@/features/case-dashboard/components/LocationIntelligencePanel';
import {
  type CaseLocationIntelligencePayload,
  validateCaseLocationIntelligencePayload,
} from '@/features/case-dashboard/components/locationContracts';
import type { GrievanceDetail } from '@/shared/api';

function buildDetail(overrides?: Partial<GrievanceDetail>): GrievanceDetail {
  return {
    grievance_id: 'CIP-DEMO-2026-0042',
    case_reference: 'CIP-DEMO-2026-0042',
    title: 'Unauthorized UPI Collect Request Fraud',
    summary: 'Operational synopsis.',
    domain_id: 'CYBERCRIME',
    domain_label: 'Cybercrime',
    category_id: 'CYBER_FINANCIAL_FRAUD',
    category_label: 'Online Financial Fraud',
    workspace_id: 'CYBERCRIME_WORKSPACE',
    status: 'IN_REVIEW',
    priority: 'P1',
    severity: 'CRITICAL',
    is_emergency: true,
    is_restricted: false,
    jurisdiction_id: 'DIST-01',
    jurisdiction_label: 'District-01 Metro North',
    department_id: 'DEPT-CYBER-FIN-FRAUD',
    citizen_contact_masked: 'Citizen-Demo-0042',
    incident_location_label: 'Sector 7 Approximate',
    intake_channel: 'Web Portal',
    evidence_count: 1,
    assigned_officer_id: 'actor_fin',
    assigned_officer_name: 'M. Joshi',
    sla_state: 'AT_RISK',
    sla_remaining_hours: 4,
    submitted_at: '2026-12-01T09:00:00Z',
    updated_at: '2026-12-02T11:30:00Z',
    version: 5,
    dynamic_fields: {},
    is_demo: true,
    workflow_stage_id: 'STAGE_NODAL_FREEZE',
    classification_status: 'CLASSIFIED',
    config_id: 'CASE_CYBER_FINANCIAL_FRAUD',
    prediction_status: {
      available: false,
      status: 'DISABLED_BY_FEATURE_FLAG',
      reason: 'Prediction disabled.',
    },
    allowed_next_statuses: ['ESCALATED', 'RESOLVED'],
    can_current_user_mutate: true,
    recent_timeline: [],
    ...overrides,
  };
}

function buildValidLocationPayload(
  detail: GrievanceDetail,
  overrides?: Partial<CaseLocationIntelligencePayload>,
): CaseLocationIntelligencePayload {
  return {
    grievance_id: detail.grievance_id,
    availability_status: 'AVAILABLE',
    unavailable_reason: null,
    data_provenance: 'SYNTHETIC',
    is_demo: true,
    recorded_at: '2026-12-05T10:00:00Z',
    location_summary: {
      reported_location_label: detail.incident_location_label,
      precise_location_label: 'Block B-42 Synthetic Market Lane',
      location_visibility: 'VISIBLE',
      location_source: 'OFFICER_VERIFIED',
      locality_or_ward: 'Ward 14',
      city_or_tehsil: 'Metro North',
      postal_code: '400001',
      jurisdiction_id: detail.jurisdiction_id,
      jurisdiction_label: detail.jurisdiction_label,
      jurisdiction_type: 'POLICE_DISTRICT',
      station_or_unit_name: 'Cyber Cell North',
      jurisdiction_resolution_status: 'MATCHED',
      cross_jurisdiction_note: null,
    },
    coordinates: {
      latitude: 19.07602,
      longitude: 72.87771,
      srid: 4326,
      precision: 'EXACT_POINT',
      accuracy_radius_meters: 150,
      coordinates_visibility: 'VISIBLE',
      coordinate_source: 'GEOCODER_VERIFIED',
      map_eligible: true,
    },
    nearby_incidents: {
      access_status: 'AUTHORIZED',
      unavailable_reason: null,
      search_radius_meters: 3000,
      suppressed_restricted_count: 1,
      items: [
        {
          grievance_id: 'CIP-SYNTH-2026-0108',
          case_reference: 'CIP-SYNTH-2026-0108',
          domain_label: 'Cybercrime',
          category_label: 'UPI Phishing Link',
          status: 'TRIAGE',
          priority: 'P2',
          distance_meters: 840,
          coarse_location_label: 'Sector 7 Junction',
          latitude: 19.0812,
          longitude: 72.8825,
          submitted_at: '2026-12-04T08:15:00Z',
          match_basis: 'SPATIAL_AND_CATEGORY',
          can_open_detail: true,
          is_restricted_summary: false,
        },
      ],
    },
    recurrence: {
      status: 'POTENTIAL_CLUSTER',
      unavailable_reason: null,
      cluster_id: 'CLUST-SYNTH-09',
      cluster_label: 'Sector 7 Metro Corridor',
      matching_incident_count: 4,
      time_window_days: 14,
      radius_meters: 2000,
      dominant_category_label: 'Online Financial Fraud',
      recurrence_basis: '4 matching cases in 14d within 2.00 km',
      confidence_calibration: 'UNCALIBRATED',
      officer_review_status: 'NOT_REVIEWED',
      requires_human_confirmation: true,
    },
    ...overrides,
  };
}

function renderPanel(ui: React.ReactNode) {
  function Wrapper() {
    const [qc] = useState(
      () => new QueryClient({ defaultOptions: { queries: { retry: false } } }),
    );
    return (
      <QueryClientProvider client={qc}>
        <MemoryRouter>{ui}</MemoryRouter>
      </QueryClientProvider>
    );
  }
  return render(<Wrapper />);
}

describe('B04 M08 Location Intelligence UI & Fail-Closed Contracts', () => {
  it('defaults honestly to awaiting B04 contract state with zero fabricated coordinates or nearby matches', () => {
    const detail = buildDetail();
    renderPanel(
      <LocationIntelligencePanel detail={detail} canViewSensitiveFields={false} />,
    );

    expect(screen.getByText(/Location & Jurisdiction Context/i)).toBeInTheDocument();
    expect(screen.getByText(/Sector 7 Approximate/i)).toBeInTheDocument();
    expect(screen.getByText(/District-01 Metro North \(DIST-01\)/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Coordinates & GIS index await B04 shared backend contract/i),
    ).toBeInTheDocument();
    expect(screen.queryByTestId('location-interactive-map')).not.toBeInTheDocument();
    expect(
      screen.getAllByText(/Awaiting Contract \(B04\)/i).length,
    ).toBeGreaterThanOrEqual(1);
  });

  it('rejects mismatched grievance IDs, out-of-range coordinates, and enforces defense-in-depth redaction', () => {
    const detail = buildDetail({ is_restricted: true });

    const mismatched = validateCaseLocationIntelligencePayload(
      { grievance_id: 'WRONG-ID', availability_status: 'AVAILABLE' },
      detail,
      { canViewSensitiveFields: true },
    );
    expect(mismatched.availability_status).toBe('UNAVAILABLE');
    expect(mismatched.coordinates.latitude).toBeNull();
    expect(mismatched.coordinates.map_eligible).toBe(false);

    // Restricted case read by caller without sensitive clearance strips exact coords & address.
    const leakedPayload = buildValidLocationPayload(detail, {
      coordinates: {
        latitude: 19.076,
        longitude: 72.8777,
        srid: 4326,
        precision: 'EXACT_POINT',
        accuracy_radius_meters: 50,
        coordinates_visibility: 'VISIBLE',
        coordinate_source: 'GEOCODER_VERIFIED',
        map_eligible: true,
      },
    });
    const restrictedForStandard = validateCaseLocationIntelligencePayload(
      leakedPayload,
      detail,
      { canViewSensitiveFields: false },
    );
    expect(restrictedForStandard.location_summary.precise_location_label).toBeNull();
    expect(restrictedForStandard.coordinates.latitude).toBeNull();
    expect(restrictedForStandard.coordinates.map_eligible).toBe(false);

    // Invalid coordinates are rejected cleanly.
    const invalidCoords = validateCaseLocationIntelligencePayload(
      buildValidLocationPayload(buildDetail(), {
        coordinates: {
          latitude: 140,
          longitude: 210,
          srid: 4326,
          precision: 'EXACT_POINT',
          accuracy_radius_meters: 50,
          coordinates_visibility: 'VISIBLE',
          coordinate_source: 'GEOCODER_VERIFIED',
          map_eligible: true,
        },
      }),
      buildDetail(),
      { canViewSensitiveFields: true },
    );
    expect(invalidCoords.coordinates.latitude).toBeNull();
    expect(invalidCoords.coordinates.map_eligible).toBe(false);
  });

  it('renders interactive map controls, marker inspection, nearby links, suppressed disclosure, and human recurrence review', async () => {
    const user = userEvent.setup();
    const detail = buildDetail();
    const payload = buildValidLocationPayload(detail);
    const onChangeRadius = vi.fn();
    const onReviewRecurrence = vi.fn();

    renderPanel(
      <LocationIntelligencePanel
        detail={detail}
        canViewSensitiveFields={true}
        canMutate={true}
        rawLocationIntelligence={payload}
        selectedRadiusMeters={3000}
        onChangeRadiusMeters={onChangeRadius}
        onReviewRecurrence={onReviewRecurrence}
      />,
    );

    expect(screen.getByText(/Block B-42 Synthetic Market Lane/i)).toBeInTheDocument();
    expect(screen.getByText(/19\.07602, 72\.87771 \(EPSG:4326/i)).toBeInTheDocument();
    expect(screen.getByTestId('location-interactive-map')).toBeInTheDocument();

    // Interactive map zoom, radius toggle, and marker selection
    await user.click(screen.getByRole('button', { name: /Zoom in map/i }));
    expect(screen.getByText(/Zoom 1\.5x/i)).toBeInTheDocument();

    await user.click(
      screen.getByRole('button', {
        name: /Nearby authorized incident CIP-SYNTH-2026-0108/i,
      }),
    );
    expect(screen.getByText(/\(840 m\)/i)).toBeInTheDocument();

    // Restricted nearby suppression disclosure + navigable authorized link
    expect(
      screen.getByText(/1 restricted case\(s\) within radius withheld under RBAC\/ABAC/i),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /CIP-SYNTH-2026-0108/i })).toHaveAttribute(
      'href',
      '/dashboard/cases/CIP-SYNTH-2026-0108',
    );

    // Radius selector callback
    await user.selectOptions(screen.getByLabelText(/Radius/i), '5000');
    expect(onChangeRadius).toHaveBeenCalledWith(5000);

    // Recurrence human confirmation action (never auto-executes)
    await user.click(screen.getByRole('button', { name: /Confirm Recurring Hotspot/i }));
    expect(onReviewRecurrence).toHaveBeenCalledWith('CONFIRMED_HOTSPOT');
  });

  it('passes axe accessibility audit for populated interactive location intelligence panel', async () => {
    const detail = buildDetail();
    const payload = buildValidLocationPayload(detail);
    const { container } = renderPanel(
      <LocationIntelligencePanel
        detail={detail}
        canViewSensitiveFields={true}
        canMutate={true}
        rawLocationIntelligence={payload}
      />,
    );

    const results = await axe.run(container);
    expect(results.violations).toEqual([]);
  });
});
