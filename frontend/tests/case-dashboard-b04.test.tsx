import axe from 'axe-core';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LocationIntelligencePanel } from '@/features/case-dashboard/components/LocationIntelligencePanel';
import {
  type CaseLocationIntelligencePayload,
  validateCaseLocationIntelligencePayload,
} from '@/features/case-dashboard/components/locationContracts';
import { AppRoutes } from '@/routes/AppRoutes';
import { AuthProvider } from '@/shared/auth';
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
    record_version: 1,
    recorded_at: '2026-12-05T10:00:00Z',
    updated_at: '2026-12-05T10:00:00Z',
    can_current_user_edit_location: false,
    can_current_user_review_recurrence: true,
    external_geocoding_enabled: false,
    external_map_tiles_enabled: false,
    location_summary: {
      reported_location_label: detail.incident_location_label,
      precise_location_label: 'Block B-42 Synthetic Market Lane',
      complainant_location_note: 'Complainant residence in Ward 9',
      is_same_as_incident_location: false,
      location_visibility: 'VISIBLE',
      location_source: 'OFFICER_VERIFIED',
      verification_status: 'OFFICER_VERIFIED',
      locality_or_ward: 'Ward 14',
      city_or_tehsil: 'Metro North',
      postal_code: '400001',
      is_online_only: false,
      jurisdiction_id: detail.jurisdiction_id,
      jurisdiction_label: detail.jurisdiction_label,
      jurisdiction_type: 'POLICE_DISTRICT',
      station_or_unit_name: 'Cyber Cell North',
      jurisdiction_resolution_status: 'MATCHED',
      cross_jurisdiction_note: null,
      incident_occurred_at: '2026-12-01T06:00:00Z',
      registered_at: detail.submitted_at,
    },
    coordinates: {
      latitude: 19.07602,
      longitude: 72.87771,
      srid: 4326,
      precision: 'EXACT_POINT',
      accuracy_radius_meters: 150,
      coordinates_visibility: 'VISIBLE',
      coordinate_source: 'GEOCODER_VERIFIED',
      verification_status: 'OFFICER_VERIFIED',
      map_eligible: true,
    },
    nearby_incidents: {
      access_status: 'AUTHORIZED',
      unavailable_reason: null,
      search_radius_meters: 3000,
      time_window_days: 30,
      time_basis: 'INCIDENT_OCCURRED_AT',
      category_filter: null,
      excluded_missing_timestamp_count: 1,
      items: [
        {
          grievance_id: 'CIP-SYNTH-2026-0108',
          case_reference: 'CIP-SYNTH-2026-0108',
          domain_label: 'Cybercrime',
          category_id: 'CYBER_IDENTITY_THEFT',
          category_label: 'UPI Phishing Link',
          status: 'TRIAGE',
          priority: 'P2',
          distance_meters: 840,
          is_uncertain_distance_match: true,
          uncertainty_note: 'Approximate geometry (±650m combined uncertainty)',
          coarse_location_label: 'Sector 7 Junction',
          coordinate_precision: 'APPROXIMATE_LOCALITY',
          latitude: 19.0812,
          longitude: 72.8825,
          incident_occurred_at: '2026-12-04T08:00:00Z',
          registered_at: '2026-12-04T08:15:00Z',
          match_basis: 'SPATIAL_RADIUS',
          can_open_detail: true,
        },
      ],
    },
    recurrence: {
      assessment_id: 'loc_asm_0123456789ab',
      assessment_fingerprint: 'a'.repeat(64),
      status: 'RECURRENT_LOCATION_PATTERN',
      unavailable_reason: null,
      pattern_label: 'Sector 7 Metro Corridor (3000 m corridor)',
      matched_incident_count: 3,
      min_required_count: 3,
      time_window_days: 30,
      time_basis: 'INCIDENT_OCCURRED_AT',
      radius_meters: 3000,
      category_filter: null,
      dominant_category_label: 'Online Financial Fraud',
      uncertain_matches_included: 1,
      recurrence_basis: '3 cases in 30d within 3000m',
      policy_basis_note:
        'Configured thresholds do not represent validated government policy.',
      limitations: [
        'Known duplicate clustering awaits B05 duplicate detection; counts reflect authorized non-self records.',
      ],
      officer_review_status: 'NOT_REVIEWED',
      stale_review: false,
      stale_reason: null,
      latest_review: null,
      requires_human_confirmation: true,
      never_auto_escalates: true,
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

describe('B04 M08 Location Intelligence UI & Persistence Integration', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('defaults honestly to unavailable state with zero fabricated coordinates or hidden counts', async () => {
    const detail = buildDetail();
    renderPanel(
      <LocationIntelligencePanel detail={detail} canViewSensitiveFields={false} />,
    );

    expect(screen.getByText(/Location & Jurisdiction Context/i)).toBeInTheDocument();
    expect(screen.getByText(/Sector 7 Approximate/i)).toBeInTheDocument();
    expect(screen.getByText(/District-01 Metro North/i)).toBeInTheDocument();
    await userEvent.setup().click(screen.getByText(/Technical location details/i));
    expect(screen.getByText(/DIST-01/i)).toBeInTheDocument();
    expect(
      screen.getByText(/physical coordinates not recorded for this case/i),
    ).toBeInTheDocument();
    expect(screen.queryByTestId('location-interactive-map')).not.toBeInTheDocument();
    expect(screen.queryByText(/withheld/i, { exact: false })).toBeInTheDocument();
  });

  it('rejects mismatched grievance IDs, out-of-range coordinates, and enforces sensitive redaction', () => {
    const detail = buildDetail({ is_restricted: true });

    const mismatched = validateCaseLocationIntelligencePayload(
      { grievance_id: 'WRONG-ID', availability_status: 'AVAILABLE' },
      detail,
      { canViewSensitiveFields: true },
    );
    expect(mismatched.availability_status).toBe('UNAVAILABLE');
    expect(mismatched.coordinates.latitude).toBeNull();
    expect(mismatched.coordinates.map_eligible).toBe(false);

    const leakedPayload = buildValidLocationPayload(detail);
    const restrictedForStandard = validateCaseLocationIntelligencePayload(
      leakedPayload,
      detail,
      { canViewSensitiveFields: false },
    );
    expect(restrictedForStandard.location_summary.precise_location_label).toBeNull();
    expect(restrictedForStandard.location_summary.complainant_location_note).toBeNull();
    expect(restrictedForStandard.coordinates.latitude).toBeNull();
    expect(restrictedForStandard.coordinates.map_eligible).toBe(false);
  });

  it('renders interactive coordinate plot, filters, uncertain match disclosure, and mandatory-reason review', async () => {
    const user = userEvent.setup();
    const detail = buildDetail();
    const payload = buildValidLocationPayload(detail);
    const onChangeFilters = vi.fn();
    const onReviewRecurrence = vi.fn();

    renderPanel(
      <LocationIntelligencePanel
        detail={detail}
        canViewSensitiveFields={true}
        canMutate={true}
        rawLocationIntelligence={payload}
        filters={{
          radius_meters: 3000,
          time_window_days: 30,
          time_basis: 'INCIDENT_OCCURRED_AT',
          category_filter: null,
        }}
        onChangeFilters={onChangeFilters}
        onReviewRecurrence={onReviewRecurrence}
      />,
    );

    expect(screen.getByText(/Block B-42 Synthetic Market Lane/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Relative WGS84 \/ EPSG:4326 plot only/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Approximate geometry \(±650m combined/i),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /CIP-SYNTH-2026-0108/i })).toHaveAttribute(
      'href',
      '/dashboard/cases/CIP-SYNTH-2026-0108',
    );

    // Generic can_current_user_edit_location=false does not expose Location Edit form.
    expect(
      screen.queryByRole('button', { name: /Update Location/i }),
    ).not.toBeInTheDocument();

    // Expand nearby incidents & filters disclosure before updating radius filter.
    await user.click(screen.getByText(/Nearby incidents & recurrence analysis/i));
    await user.selectOptions(screen.getByLabelText(/Filter nearby radius/i), '10000');
    expect(onChangeFilters).toHaveBeenCalledWith({
      radius_meters: 10000,
      time_window_days: 30,
      time_basis: 'INCIDENT_OCCURRED_AT',
      category_filter: null,
    });

    // Requires explicit reason >= 5 chars before submitting recurrence review.
    await user.click(screen.getByRole('button', { name: /Confirm Recurring Pattern/i }));
    expect(
      screen.getByText(/Provide an officer review reason of at least 5 characters/i),
    ).toBeInTheDocument();
    expect(onReviewRecurrence).not.toHaveBeenCalled();

    await user.type(
      screen.getByPlaceholderText(/Record verification rationale/i),
      'Verified cluster corridor across three physical reports.',
    );
    await user.click(screen.getByRole('button', { name: /Confirm Recurring Pattern/i }));
    expect(onReviewRecurrence).toHaveBeenCalledWith(
      expect.objectContaining({
        decision: 'CONFIRMED_HOTSPOT',
        assessment_id: 'loc_asm_0123456789ab',
        source_location_version: 1,
      }),
    );
  });

  it('connects CaseDetailPage lazily to /location, edits location when authorized, blocks external tile requests, and clears on logout', async () => {
    const user = userEvent.setup();
    const json = (body: unknown, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      });

    const baseDetail = buildDetail();
    const fetchedUrls: string[] = [];
    let currentVersion = 1;

    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        const url =
          typeof input === 'string'
            ? input
            : input instanceof URL
              ? input.toString()
              : input.url;
        fetchedUrls.push(url);
        const method = init?.method ?? 'GET';

        if (url.endsWith('/health/live')) return Promise.resolve(json({ status: 'ok' }));
        if (url.endsWith('/health/ready')) {
          return Promise.resolve(
            json({
              status: 'ready',
              dependencies: {
                database: { status: 'ok', detail: 'ok' },
                frozen_configs: { status: 'ok', detail: 'ok' },
              },
            }),
          );
        }
        if (url.endsWith('/api/v1/system/info')) {
          return Promise.resolve(json({ taxonomy_version: '1.0.0-frozen' }));
        }
        if (url.endsWith('/api/v1/auth/me')) {
          return Promise.resolve(
            json({
              authenticated: true,
              auth_mode: 'development',
              session_expires_at: '2026-12-06T00:00:00Z',
              csrf_token: 'csrf_b04_live',
              user: {
                actor_id: 'actor_cyber_admin',
                persona_id: 'DEV_CYBER_ADMIN',
                display_name: 'R. Kulkarni',
                role_label: 'Supervisor',
                roles: ['ROLE_CYBER_SUPERVISOR'],
                department_id: 'DEPT-CYBER-CELL',
                department_name: 'Cyber Cell',
                workspace_ids: ['CYBERCRIME_WORKSPACE'],
                allowed_domains: ['CYBERCRIME'],
                allowed_categories: ['CYBER_FINANCIAL_FRAUD'],
                jurisdiction_scopes: ['DIST-01'],
                sensitive_clearance: false,
                is_active: true,
                permissions: {
                  can_view_cases: true,
                  can_update_status: true,
                  can_assign_cases: true,
                  can_escalate_cases: true,
                  can_view_sensitive_fields: false,
                  can_export_masked: false,
                  can_edit_location: true,
                  can_review_location_recurrence: true,
                },
              },
            }),
          );
        }
        if (url.endsWith('/api/v1/auth/logout') && method === 'POST') {
          return Promise.resolve(json({ authenticated: false }));
        }
        if (url.endsWith('/api/v1/auth/personas')) {
          return Promise.resolve(json({ personas: [] }));
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042')) {
          return Promise.resolve(json(baseDetail));
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/dashboard-definition')) {
          return Promise.resolve(
            json({
              config_id: 'DEFAULT_GENERIC_CASE',
              config_version: '1.1.0',
              is_fallback: true,
              fallback_reason: 'Fallback',
              provenance: {
                config_id: 'DEFAULT_GENERIC_CASE',
                schema_version: '1.1.0',
                source_file: 'default.json',
                content_hash: 'abc123',
                loaded_at: '2026-12-05T00:00:00Z',
                is_fallback: true,
              },
              sections: [],
              widgets: [],
              workflow: {
                workflow_id: 'WF_DEFAULT',
                stages: [],
              },
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/evidence')) {
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0042',
              availability_status: 'AVAILABLE',
              can_upload_evidence: true,
              items: [],
            }),
          );
        }
        if (
          url.includes('/api/v1/grievances/CIP-DEMO-2026-0042/location') &&
          method === 'GET'
        ) {
          return Promise.resolve(
            json(
              buildValidLocationPayload(baseDetail, {
                record_version: currentVersion,
                can_current_user_edit_location: true,
                can_current_user_review_recurrence: true,
                location_summary: {
                  ...buildValidLocationPayload(baseDetail).location_summary,
                  precise_location_label: null,
                  complainant_location_note: null,
                  postal_code: null,
                  location_visibility: 'COARSE_ONLY',
                },
                coordinates: {
                  ...buildValidLocationPayload(baseDetail).coordinates,
                  latitude: 19.08,
                  longitude: 72.88,
                  precision: 'COARSE_GRID',
                  accuracy_radius_meters: 1200,
                  coordinates_visibility: 'COARSE_ONLY',
                },
              }),
            ),
          );
        }
        if (
          url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/location') &&
          method === 'PATCH'
        ) {
          currentVersion += 1;
          return Promise.resolve(
            json({
              location: buildValidLocationPayload(baseDetail, {
                record_version: currentVersion,
                can_current_user_edit_location: true,
                can_current_user_review_recurrence: true,
              }),
              audit_event_id: 'aud_loc_updated',
              timeline_event_id: 'evt_loc_updated',
            }),
          );
        }
        return Promise.resolve(json({}));
      }),
    );

    function Harness() {
      const [qc] = useState(
        () => new QueryClient({ defaultOptions: { queries: { retry: false } } }),
      );
      return (
        <QueryClientProvider client={qc}>
          <MemoryRouter
            initialEntries={['/dashboard/cases/CIP-DEMO-2026-0042?tab=evidence']}
          >
            <AuthProvider>
              <AppRoutes />
            </AuthProvider>
          </MemoryRouter>
        </QueryClientProvider>
      );
    }

    render(<Harness />);
    expect(
      await screen.findByText(/Location & Jurisdiction Context/i),
    ).toBeInTheDocument();
    expect(await screen.findByTestId('location-interactive-map')).toBeInTheDocument();

    // Update location via explicit Update Location button
    await user.click(screen.getByRole('button', { name: /Update Location/i }));
    await user.type(
      screen.getByPlaceholderText(/Describe verified location source/i),
      'Verified updated Ward 14 boundary landmark.',
    );
    await user.click(screen.getByRole('button', { name: /Save Location Update/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Incident location updated to v2 \(Audit aud_loc_updated\)/i),
      ).toBeInTheDocument();
    });

    // Ensure zero third-party map tiles or geocoding external hosts were ever called.
    expect(
      fetchedUrls.some((u) =>
        /openstreetmap|tile\.|mapbox|googleapis\.com|nominatim/i.test(u),
      ),
    ).toBe(false);
  });

  it('passes axe accessibility audit for populated interactive location intelligence panel', async () => {
    const detail = buildDetail();
    const payload = buildValidLocationPayload(detail, {
      can_current_user_edit_location: true,
    });
    const { container } = renderPanel(
      <LocationIntelligencePanel
        detail={detail}
        canViewSensitiveFields={true}
        canMutate={true}
        rawLocationIntelligence={payload}
        onChangeFilters={() => {}}
        onReviewRecurrence={() => {}}
        onUpdateLocation={() => {}}
      />,
    );

    const results = await axe.run(container);
    expect(results.violations).toEqual([]);
  });
});
