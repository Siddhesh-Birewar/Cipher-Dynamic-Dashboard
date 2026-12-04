import { ArrowLeft, MapPin, ShieldAlert } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import { EmptyState, UnavailableState } from '@/shared/components/feedback';
import {
  AssignmentIndicator,
  CaseReference,
  DomainBadge,
  EmergencyIndicator,
  EvidenceFileCard,
  PredictionAvailabilityIndicator,
  PriorityBadge,
  ProgressIndicator,
  SensitiveDataPlaceholder,
  SeverityBadge,
  SLAIndicator,
  StatusBadge,
  WorkflowStep,
} from '@/shared/components/grievance';
import { ContentGrid, PageContainer, PageHeader } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';

export function CasePreviewPage() {
  const { caseId = 'CIP-DEMO-2026-0042' } = useParams();

  return (
    <PageContainer>
      <PageHeader
        title={`Case Investigation Preview — ${caseId}`}
        subtitle="Individual Case Intelligence layout preview built on shared D02 components. All fields and indicators are fictional placeholders."
        breadcrumbs={[
          { label: 'Administrator Preview', to: '/preview/admin' },
          { label: caseId },
        ]}
        badge={
          <div className="flex flex-wrap items-center gap-1.5">
            <EmergencyIndicator active label="Emergency" />
            <StatusBadge status="ESCALATED" compact />
          </div>
        }
        actions={
          <Button variant="secondary" size="sm" asChild>
            <Link to="/preview/admin">
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Admin Queue
            </Link>
          </Button>
        }
      />

      {/* Case Header Summary Strip */}
      <InformationCard
        title="Case Header & Routing Metadata"
        description="Shared M01 visual framing (domain-agnostic)"
        headerAction={
          <AssignmentIndicator
            department="Cyber Financial Cell"
            officerName="Insp. R. Kulkarni"
          />
        }
      >
        <div className="flex flex-wrap items-center gap-2 border-b border-[var(--cipher-border)] pb-3">
          <CaseReference trackingCode={caseId} internalId="UUID-DEMO-0042" />
          <DomainBadge domain="CYBERCRIME" subdomain="UPI Fraud" />
          <PriorityBadge priority="CRITICAL" />
          <SeverityBadge severity="HIGH" />
          <SLAIndicator state="AT_RISK" remainingLabel="3h 20m remaining" />
        </div>
        <KeyValueList
          className="mt-3"
          items={[
            { label: 'Registered At (UTC)', value: '2026-12-03T09:15:00Z', mono: true },
            { label: 'Submission Channel', value: 'National Portal Intake (Demo)' },
            { label: 'Jurisdiction', value: 'Pune Urban · Cyber Police Station (Demo)' },
            { label: 'Preferred Language', value: 'Marathi / English' },
          ]}
        />
      </InformationCard>

      <ContentGrid columns={2}>
        {/* Complainant & Sensitive Masking Preview */}
        <InformationCard
          title="Complainant & PII Protection"
          description="Demonstrates M02 masking controls"
        >
          <div className="space-y-3">
            <KeyValueList
              items={[
                {
                  label: 'Complainant Identity',
                  value: 'Citizen #CIT-DEMO-881 (Masked)',
                },
                {
                  label: 'Incident Location',
                  value: (
                    <span className="inline-flex items-center gap-1">
                      <MapPin
                        className="h-3.5 w-3.5 text-[var(--cipher-info)]"
                        aria-hidden="true"
                      />
                      Shivajinagar Jurisdiction (Demo)
                    </span>
                  ),
                },
              ]}
            />
            <SensitiveDataPlaceholder
              fieldLabel="Verified Phone Contact"
              maskedPreview="+91 ••••• •4821"
              reason="Protected behind server-side clearance policy (D04/D07-B)"
            />
          </div>
        </InformationCard>

        {/* Dynamic Domain-Specific Fields Example */}
        <InformationCard
          title="Domain-Specific Dynamic Fields (Schema Preview)"
          description="Rendered from typed props — zero domain hardcoding in shared components"
        >
          <KeyValueList
            items={[
              { label: 'Fraud Channel (Required)', value: 'UPI' },
              { label: 'Reported Loss (INR)', value: '₹ 48,500 (Demo)', mono: true },
              { label: 'Transaction Reference', value: 'UTR-••••-••••-7721', mono: true },
              {
                label: 'Verified Recovery (Officer Only)',
                value: 'Pending Bank Nodal Confirmation',
              },
            ]}
          />
        </InformationCard>

        {/* Workflow Preview */}
        <InformationCard
          title="Dynamic Workflow Stages (Preview)"
          description="Category-specific stages rendered via shared WorkflowStep primitives"
        >
          <div className="space-y-3">
            <ProgressIndicator label="Stage Completion" completed={2} total={4} />
            <ol className="space-y-2">
              <WorkflowStep stepNumber={1} title="Intake Validation" status="completed" />
              <WorkflowStep
                stepNumber={2}
                title="Officer Triage & Label Confirmation"
                status="active"
                checkpointNote="Requires officer verification before nodal freeze request."
              />
              <WorkflowStep
                stepNumber={3}
                title="Nodal Coordination & Evidence Review"
                status="pending"
              />
            </ol>
          </div>
        </InformationCard>

        {/* Evidence Preview */}
        <InformationCard
          title="Evidence Vault (Preview)"
          description="M07 attachment metadata and access-gating cards"
        >
          <div className="space-y-3">
            <EvidenceFileCard
              fileName="demo_upi_statement_redacted.pdf"
              mediaType="document"
              sizeLabel="412 KB"
              uploadedAt="2026-12-03"
              scanStatus="CLEAN"
              checksumShort="8f2a...91c4"
              ocrSummary="Ref #UTR99201XX · Timestamp 2026-12-02 (Demo placeholder)"
            />
            <div className="flex items-center gap-2 text-xs text-[var(--cipher-text-secondary)]">
              <ShieldAlert
                className="h-3.5 w-3.5 text-[var(--cipher-warning)]"
                aria-hidden="true"
              />
              <span>Actual uploads and signed URLs are implemented in D08.</span>
            </div>
          </div>
        </InformationCard>

        {/* Prediction Unavailable State */}
        <InformationCard
          title="Resolution Time Prediction (M11)"
          headerAction={<PredictionAvailabilityIndicator availability="UNAVAILABLE" />}
        >
          <UnavailableState
            title="Empirical Prediction Unavailable"
            badgeText="UNAVAILABLE"
            reason="No validated resolution-time dataset or calibrated survival model exists yet for this domain. SLA policy deadlines remain separate and deterministic."
          />
        </InformationCard>

        {/* Historical Case Memory Placeholder */}
        <InformationCard
          title="Historical Case Memory (M09 Placeholder)"
          description="Retrieval panel reserved for D08 privacy-verified integration"
        >
          <EmptyState
            title="Historical Case Retrieval Deferred to D08"
            description="Similar-case retrieval remains disabled pending PII redaction and retrieval evaluation (v1_feature_flags.json)."
          />
        </InformationCard>
      </ContentGrid>
    </PageContainer>
  );
}
