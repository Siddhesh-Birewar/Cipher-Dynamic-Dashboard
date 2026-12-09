import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { CaseAnalyticsReportsPanel } from '../src/features/case-dashboard/components/CaseAnalyticsReportsPanel';
import type {
  CaseAnalyticsApiResponse,
  CaseReportPreviewApiResponse,
} from '../src/shared/api';

const sampleAnalytics: CaseAnalyticsApiResponse = {
  grievance_id: 'CIP-DEMO-2026-0042',
  case_reference: 'CIP-DEMO-2026-0042',
  title: 'Unauthorized UPI Transaction Fraud',
  status: 'IN_PROGRESS',
  priority: 'HIGH',
  severity: 'HIGH',
  domain_label: 'Cybercrime',
  category_label: 'Online Financial Fraud',
  is_restricted: false,
  is_demo: true,
  ml_prediction_status: 'UNAVAILABLE',
  ml_prediction_notice:
    'Operational ML predictions remain UNAVAILABLE (CASE-M12-04). Metrics here are deterministic rules.',
  sla_workflow_provenance_notice:
    'SLA policy provenance: DEMONSTRATION; Workflow provenance: DEMONSTRATION.',
  completeness: {
    applicable_fields_count: 8,
    populated_fields_count: 6,
    missing_fields_count: 2,
    excluded_not_applicable_count: 2,
    excluded_restricted_count: 1,
    excluded_unavailable_count: 1,
    overall_completeness_pct: 75.0,
    required_applicable_count: 4,
    required_populated_count: 3,
    required_completeness_pct: 75.0,
    missing_required_labels: ['Transaction Reference Number'],
    by_category: [
      {
        bucket_key: 'config_fields',
        label: 'Category Configuration Fields',
        applicable_count: 4,
        populated_count: 3,
        missing_count: 1,
        excluded_count: 2,
        completeness_pct: 75.0,
      },
      {
        bucket_key: 'intake_record',
        label: 'Citizen Intake & Identity',
        applicable_count: 2,
        populated_count: 2,
        missing_count: 0,
        excluded_count: 1,
        completeness_pct: 100.0,
      },
    ],
    field_details: [],
    completeness_vs_progress_note:
      'Case data completeness measures populated applicable fields (6/8), whereas workflow progress measures stage/task advancement (40.0%).',
  },
  investigation_time: {
    submitted_at: '2026-12-01T10:00:00Z',
    first_assigned_at: '2026-12-01T12:00:00Z',
    first_resolved_at: null,
    verified_closed_at: null,
    reopened_at: null,
    computed_at: '2026-12-08T10:00:00Z',
    is_closed: false,
    is_reopened: false,
    reopening_cycles: 0,
    total_calendar_elapsed_hours: 168.0,
    time_to_first_assignment_hours: 2.0,
    time_to_first_resolution_hours: null,
    sla_paused_hours: 4.5,
    active_investigation_hours: 163.5,
    sla_elapsed_hours: 163.5,
    sla_remaining_hours: 12.0,
    sla_overdue_hours: 0.0,
    sla_state: 'AT_RISK',
    clock_anomaly_detected: false,
    clock_anomaly_notes: [],
    missing_timestamp_fields: ['first_resolved_at'],
    stage_durations: [
      {
        stage_key: 'SUBMITTED',
        label: 'Submitted / Intake Queue',
        duration_hours: 2.0,
        interval_count: 1,
        is_current: false,
        has_missing_timestamps: false,
      },
      {
        stage_key: 'IN_PROGRESS',
        label: 'Active Field / Desk Investigation',
        duration_hours: 166.0,
        interval_count: 1,
        is_current: true,
        has_missing_timestamps: false,
      },
    ],
    timing_basis_note:
      'Calendar elapsed hours minus verified SLA pause hours; overlapping intervals merged.',
  },
  workflow_progress: {
    workflow_id: 'WF_CYBER_01',
    workflow_label: 'Cybercrime Investigation Workflow (Demo)',
    workflow_provenance: 'DEMONSTRATION',
    current_stage_id: 'STAGE_INVESTIGATION',
    overall_progress_pct: 40.0,
    required_stages_total: 4,
    required_stages_completed: 1,
    total_tasks: 5,
    completed_tasks: 2,
    pending_tasks: 2,
    in_progress_tasks: 1,
    cancelled_tasks: 0,
    open_coordination_requests: 0,
    open_info_requests: 1,
    unreviewed_citizen_responses: 1,
    total_notes: 2,
    pending_recommendations: 0,
    resolution_proposals_count: 0,
    stage_breakdown: [],
  },
  risk_indicators: [
    {
      indicator_code: 'RISK_SLA_PRESSURE',
      title: 'SLA Deadline Pressure',
      triggered: true,
      severity: 'HIGH',
      rationale: 'SLA state is AT_RISK (overdue 0.0h).',
      threshold_rule: 'Triggered when SLA state is BREACHED or AT_RISK.',
      observed_value: 'AT_RISK',
      is_statistical_prediction: false,
    },
    {
      indicator_code: 'RISK_CITIZEN_RESPONSE_PENDING',
      title: 'Unreviewed Citizen Communication',
      triggered: true,
      severity: 'MODERATE',
      rationale: '1 unreviewed citizen reply, 1 awaiting info request.',
      threshold_rule: 'Triggered when pending citizen reply > 0.',
      observed_value: '1 pending / 1 open',
      is_statistical_prediction: false,
    },
  ],
  active_risk_count: 2,
  highest_risk_severity: 'HIGH',
  related_grievances: {
    duplicate_candidates_count: 1,
    confirmed_duplicates_count: 0,
    historical_matches_count: 2,
    location_recurrence_count: 3,
    location_recurrence_status: 'THRESHOLD_MET',
    hidden_restricted_excluded: true,
    corpus_isolation_notice:
      'Restricted cases outside clearance and synthetic ML corpora are excluded.',
    items: [
      {
        grievance_id: 'CIP-DEMO-2026-0041',
        case_reference: 'CIP-DEMO-2026-0041',
        relationship_kind: 'DUPLICATE_CANDIDATE',
        status: 'IN_PROGRESS',
        category_label: 'Online Financial Fraud',
        jurisdiction_label: 'DIST-01',
        similarity_or_distance_note: 'Status: SUSPECTED_DUPLICATE',
        review_decision: 'PENDING_REVIEW',
      },
    ],
  },
  generated_at: '2026-12-08T10:00:00Z',
};

const samplePreview: CaseReportPreviewApiResponse = {
  export_schema_version: '1.0.0',
  report_id: 'rpt_b09_sample_01',
  grievance_id: 'CIP-DEMO-2026-0042',
  case_reference: 'CIP-DEMO-2026-0042',
  report_type: 'CASE_SUMMARY',
  report_title: 'Case Executive & Analytics Summary Report',
  redaction_profile: 'REDACTED_EXTERNAL',
  effective_redaction_rules: [
    'All complainant/officer names, emails, phones & IDs set to [REDACTED]',
  ],
  excluded_fields_summary: [
    'Complainant & officer identities',
    'Precise GPS coordinates',
  ],
  record_limit_applied: 100,
  records_included_count: 2,
  records_truncated: false,
  is_restricted_case: false,
  provenance: {
    system_name: 'CIPHER Public Grievance Analytics & Reporting',
    is_demo_record: true,
    data_provenance_label: 'DEMONSTRATION FIXTURE',
    sla_workflow_provenance: 'DEMONSTRATION',
    ml_prediction_status: 'UNAVAILABLE',
    redaction_profile_applied: 'REDACTED_EXTERNAL',
    official_endorsement_disclaimer:
      'NOT AN OFFICIALLY SIGNED OR ELECTRONICALLY ENDORSED RECORD. Generated on demand by CIPHER operational case workspace.',
    provenance_notice: 'Source: CIPHER_D05_DEV_FIXTURE.',
    generated_at: '2026-12-08T10:00:00Z',
    generated_by_actor_id: '[REDACTED]',
    generated_by_role: 'District Administrator',
  },
  sections: [
    {
      section_id: 'sec_case_overview',
      title: '1. Case Overview & Authorized Identity Context',
      key_values: [{ label: 'Complainant Reference', value: '[REDACTED]' }],
      paragraphs: [],
      tables: [],
    },
  ],
  analytics_snapshot: {
    overall_completeness_pct: 75.0,
    ml_prediction_status: 'UNAVAILABLE',
  },
};

describe('CaseAnalyticsReportsPanel (B09 M20/M21)', () => {
  it('renders deterministic M20 analytics, excludes N/A from denominator, and shows risk indicators', () => {
    render(
      <CaseAnalyticsReportsPanel
        analytics={sampleAnalytics}
        analyticsLoading={false}
        analyticsError={null}
        onRetryAnalytics={vi.fn()}
        reportPreview={null}
      />,
    );

    expect(
      screen.getByText(
        /Deterministic Operational Analytics · ML Predictions: UNAVAILABLE/i,
      ),
    ).toBeInTheDocument();
    expect(screen.getByText('75.0%')).toBeInTheDocument();
    expect(screen.getByText('40.0%')).toBeInTheDocument();
    expect(screen.getByText(/Excluded Not Applicable: 2/i)).toBeInTheDocument();
    expect(screen.getByText(/Excluded Restricted: 1/i)).toBeInTheDocument();
    expect(screen.getByText(/Active Field \/ Desk Investigation/i)).toBeInTheDocument();
    expect(screen.getByText('SLA Deadline Pressure')).toBeInTheDocument();
    expect(screen.getByText('TRIGGERED · HIGH')).toBeInTheDocument();
    expect(screen.getByText('CIP-DEMO-2026-0041')).toBeInTheDocument();
  });

  it('triggers preview, PDF, JSON, and CSV actions with selected report type and redaction profile', () => {
    const onPreview = vi.fn();
    const onPdf = vi.fn();
    const onExport = vi.fn();

    render(
      <CaseAnalyticsReportsPanel
        analytics={sampleAnalytics}
        analyticsLoading={false}
        analyticsError={null}
        onRetryAnalytics={vi.fn()}
        reportPreview={samplePreview}
        reportError="SUPERVISOR_AUTHORIZED denied for current role."
        onPreviewReport={onPreview}
        onDownloadPdf={onPdf}
        onDownloadExport={onExport}
      />,
    );

    fireEvent.click(screen.getByRole('button', { name: /Generate report/i }));

    fireEvent.change(screen.getByLabelText('Report Type'), {
      target: { value: 'EVIDENCE_INVENTORY' },
    });
    fireEvent.change(screen.getByLabelText('Redaction Profile'), {
      target: { value: 'REDACTED_EXTERNAL' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Preview Redacted Report/i }));
    expect(onPreview).toHaveBeenCalledWith({
      report_type: 'EVIDENCE_INVENTORY',
      redaction_profile: 'REDACTED_EXTERNAL',
      include_related_summary: true,
      max_timeline_events: 100,
    });

    fireEvent.click(screen.getByRole('button', { name: /Download A4 PDF/i }));
    expect(onPdf).toHaveBeenCalledWith({
      report_type: 'EVIDENCE_INVENTORY',
      redaction_profile: 'REDACTED_EXTERNAL',
      include_related_summary: true,
      max_timeline_events: 100,
    });

    fireEvent.click(screen.getByRole('button', { name: /Export CSV/i }));
    expect(onExport).toHaveBeenCalledWith({
      report_type: 'EVIDENCE_INVENTORY',
      export_format: 'CSV',
      redaction_profile: 'REDACTED_EXTERNAL',
      max_records: 250,
    });

    fireEvent.click(screen.getByRole('button', { name: /Export JSON/i }));
    expect(onExport).toHaveBeenCalledWith({
      report_type: 'EVIDENCE_INVENTORY',
      export_format: 'JSON',
      redaction_profile: 'REDACTED_EXTERNAL',
      max_records: 250,
    });

    expect(
      screen.getByText(/NOT AN OFFICIALLY SIGNED OR ELECTRONICALLY ENDORSED RECORD/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/SUPERVISOR_AUTHORIZED denied for current role/i),
    ).toBeInTheDocument();
  });
});
