import { useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Clock,
  Info,
  Layers,
  ShieldCheck,
} from 'lucide-react';
import {
  ChartContainer,
  DataTable,
  FilterControl,
  InformationCard,
  KeyValueList,
  MetricCard,
  PaginationControl,
  SearchInput,
  TableHeader,
  type DataTableColumn,
} from '@/shared/components/data-display';
import {
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import {
  AIRecommendationCard,
  AssignmentIndicator,
  AuditEventCard,
  CaseReference,
  ConfidenceIndicator,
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
  TimelineItem,
  WorkflowStep,
} from '@/shared/components/grievance';
import {
  ContentGrid,
  PageContainer,
  PageHeader,
  SectionHeader,
} from '@/shared/components/layout';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
  Button,
  Checkbox,
  ConfirmationDialog,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
  IconButton,
  Input,
  Label,
  RadioGroup,
  RadioGroupItem,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  Separator,
  Switch,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
  Textarea,
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '@/shared/components/ui';
import { chartTokens, colorTokens } from '@/shared/design-system/tokens/tokens';
import { typographyScale } from '@/shared/design-system/typography/typography';

interface DemoRow {
  id: string;
  domain: string;
  title: string;
  priority: string;
  status: string;
}

const DEMO_TABLE_ROWS: DemoRow[] = [
  {
    id: 'CIP-DEMO-2026-0011',
    domain: 'CYBERCRIME',
    title: 'Unauthorized UPI merchant debit (Fictional)',
    priority: 'HIGH',
    status: 'IN_REVIEW',
  },
  {
    id: 'CIP-DEMO-2026-0012',
    domain: 'PROPERTY_THEFT',
    title: 'Commercial storage burglary report (Fictional)',
    priority: 'MEDIUM',
    status: 'ASSIGNED',
  },
  {
    id: 'CIP-DEMO-2026-0013',
    domain: 'CUSTOM_CIVIC_INFRA',
    title: 'Unmapped domain fallback demonstration (Fictional)',
    priority: 'UNKNOWN_TIER',
    status: 'LEGACY_PENDING_SYNC',
  },
];

export function DesignSystemShowcasePage() {
  const [search, setSearch] = useState('');
  const [filterVal, setFilterVal] = useState('ALL');
  const [page, setPage] = useState(1);
  const [selectValue, setSelectValue] = useState('CYBERCRIME');
  const [checked, setChecked] = useState(true);
  const [radioVal, setRadioVal] = useState('standard');
  const [switchVal, setSwitchVal] = useState(true);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [confirmOutcome, setConfirmOutcome] = useState<string | null>(null);
  const [revealRequested, setRevealRequested] = useState(false);

  const filteredRows = DEMO_TABLE_ROWS.filter((row) => {
    const matchesDomain = filterVal === 'ALL' || row.domain === filterVal;
    const matchesQuery =
      !search ||
      row.id.toLowerCase().includes(search.toLowerCase()) ||
      row.title.toLowerCase().includes(search.toLowerCase());
    return matchesDomain && matchesQuery;
  });

  const columns: DataTableColumn<DemoRow>[] = [
    {
      key: 'id',
      header: 'Reference',
      render: (row) => <CaseReference trackingCode={row.id} />,
    },
    {
      key: 'domain',
      header: 'Domain',
      render: (row) => <DomainBadge domain={row.domain} />,
    },
    {
      key: 'title',
      header: 'Summary (Demo)',
      render: (row) => <span>{row.title}</span>,
    },
    {
      key: 'priority',
      header: 'Priority',
      render: (row) => <PriorityBadge priority={row.priority} />,
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => <StatusBadge status={row.status} compact />,
    },
  ];

  return (
    <PageContainer>
      <PageHeader
        title="CIPHER Design System Showcase"
        subtitle="Isolated development gallery of shared tokens, accessible controls, data primitives, and grievance intelligence components. All values shown are fictional demonstration data."
        breadcrumbs={[{ label: 'Development' }, { label: 'Design System Showcase' }]}
        badge={
          <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/50 bg-[var(--cipher-warning-subtle)] px-2 py-0.5 text-xs font-semibold text-[var(--cipher-warning)]">
            Dev-Only · Fictional Demo Data
          </span>
        }
      />

      {/* 1. Typography & 2. Colour Tokens */}
      <section aria-labelledby="sec-tokens" className="space-y-4">
        <SectionHeader
          title="1. Colour Tokens & 2. Typography Scale"
          description="WCAG AA verified dark command-centre tokens and system-first typography."
        />
        <ContentGrid columns={2}>
          <InformationCard title="Colour Tokens (CSS Variables)">
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {Object.entries(colorTokens).map(([key, token]) => (
                <div
                  key={key}
                  className="flex items-center gap-3 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-2"
                >
                  <span
                    className="h-7 w-7 shrink-0 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)]"
                    style={{ backgroundColor: `var(${token.cssVar})` }}
                    aria-hidden="true"
                  />
                  <div className="min-w-0">
                    <div className="truncate font-mono text-xs font-semibold text-[var(--cipher-text-primary)]">
                      {token.hex}
                    </div>
                    <div className="truncate text-[11px] text-[var(--cipher-text-secondary)]">
                      {token.cssVar}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </InformationCard>

          <InformationCard title="Typography Scale">
            <div className="space-y-3">
              {Object.values(typographyScale).map((entry) => (
                <div
                  key={entry.label}
                  className="flex flex-wrap items-baseline justify-between gap-2 border-b border-[var(--cipher-border)] pb-2 last:border-b-0 last:pb-0"
                >
                  <span className={entry.className}>{entry.label}</span>
                  <span className="font-mono text-[11px] text-[var(--cipher-text-secondary)]">
                    {entry.size} · w{entry.weight}
                  </span>
                </div>
              ))}
            </div>
          </InformationCard>
        </ContentGrid>
      </section>

      {/* 3. Buttons & Inputs + 4. Form Controls & Disclosure */}
      <section aria-labelledby="sec-controls" className="space-y-4">
        <SectionHeader
          title="3. Buttons & Inputs · 4. Form Controls, Tabs & Accordion"
          description="Accessible Radix UI primitives with high-contrast keyboard focus rings."
        />
        <ContentGrid columns={2}>
          <InformationCard title="Buttons, Inputs & Textarea">
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-2">
                <Button variant="primary">Primary Action</Button>
                <Button variant="secondary">Secondary</Button>
                <Button variant="outline">Outline</Button>
                <Button variant="ghost">Ghost</Button>
                <Button variant="destructive">Escalate / Critical</Button>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <IconButton
                      aria-label="Design token info"
                      variant="secondary"
                      icon={<Info className="h-4 w-4" aria-hidden="true" />}
                    />
                  </TooltipTrigger>
                  <TooltipContent>Tooltip primitive with keyboard focus</TooltipContent>
                </Tooltip>
              </div>
              <Separator />
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label htmlFor="demo-case-title">Grievance Subject</Label>
                  <Input
                    id="demo-case-title"
                    defaultValue="Demo financial transfer dispute"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="demo-domain-select">Domain</Label>
                  <Select value={selectValue} onValueChange={setSelectValue}>
                    <SelectTrigger id="demo-domain-select" aria-label="Domain selector">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="CYBERCRIME">Cybercrime</SelectItem>
                      <SelectItem value="WOMEN_SAFETY">Women Safety</SelectItem>
                      <SelectItem value="CHILD_PROTECTION">Child Protection</SelectItem>
                      <SelectItem value="PROPERTY_THEFT">Property &amp; Theft</SelectItem>
                      <SelectItem value="GENERAL_GRIEVANCES">General Intake</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="space-y-1">
                <Label htmlFor="demo-notes">Investigation Note (Demo)</Label>
                <Textarea
                  id="demo-notes"
                  placeholder="Enter factual investigation observations..."
                />
              </div>
            </div>
          </InformationCard>

          <InformationCard title="Selection Controls, Tabs & Accordion">
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-6">
                <label className="inline-flex cursor-pointer items-center gap-2 text-sm">
                  <Checkbox
                    checked={checked}
                    onCheckedChange={(v) => {
                      setChecked(v === true);
                    }}
                  />
                  <span>Require override reason</span>
                </label>

                <label className="inline-flex cursor-pointer items-center gap-2 text-sm">
                  <Switch checked={switchVal} onCheckedChange={setSwitchVal} />
                  <span>Mask PII fields</span>
                </label>
              </div>

              <RadioGroup
                value={radioVal}
                onValueChange={setRadioVal}
                aria-label="Routing mode"
                className="flex flex-wrap gap-4"
              >
                <label className="inline-flex cursor-pointer items-center gap-2 text-sm">
                  <RadioGroupItem value="standard" />
                  <span>Standard Queue</span>
                </label>
                <label className="inline-flex cursor-pointer items-center gap-2 text-sm">
                  <RadioGroupItem value="specialist" />
                  <span>Restricted Specialist</span>
                </label>
              </RadioGroup>

              <Tabs defaultValue="summary">
                <TabsList>
                  <TabsTrigger value="summary">Overview Tab</TabsTrigger>
                  <TabsTrigger value="schema">Accordion Demo</TabsTrigger>
                </TabsList>
                <TabsContent value="summary">
                  <KeyValueList
                    items={[
                      { label: 'Selected Domain', value: selectValue, mono: true },
                      { label: 'Routing Mode', value: radioVal },
                    ]}
                  />
                </TabsContent>
                <TabsContent value="schema">
                  <Accordion type="single" collapsible>
                    <AccordionItem value="item-1">
                      <AccordionTrigger>
                        Schema-driven domain rules (D05)
                      </AccordionTrigger>
                      <AccordionContent>
                        Components accept typed props so D05 configuration resolvers can
                        render any grievance domain uniformly.
                      </AccordionContent>
                    </AccordionItem>
                  </Accordion>
                </TabsContent>
              </Tabs>
            </div>
          </InformationCard>
        </ContentGrid>
      </section>

      {/* 5. Metric Cards & 6. Badges */}
      <section aria-labelledby="sec-badges" className="space-y-4">
        <SectionHeader
          title="5. Metric Cards & 6. Priority, Status, Domain & Fallback Badges"
          description="Every semantic indicator pairs colour with explicit icon + text + accessible label, and handles unrecognized values safely."
        />
        <ContentGrid columns={4}>
          <MetricCard
            label="Active Queue (Demo)"
            value="148"
            tone="info"
            icon={<Layers className="h-4 w-4" />}
            helperText="Across 4 active domains"
          />
          <MetricCard
            label="Emergency Escalations"
            value="7"
            tone="critical"
            icon={<AlertTriangle className="h-4 w-4" />}
            helperText="Immediate officer review"
          />
          <MetricCard
            label="SLA At Risk"
            value="19"
            tone="warning"
            icon={<Clock className="h-4 w-4" />}
            helperText="Within 12h of deadline"
          />
          <MetricCard
            label="Verified Resolutions"
            value="92%"
            tone="success"
            icon={<ShieldCheck className="h-4 w-4" />}
            helperText="Fictional sample KPI"
          />
        </ContentGrid>

        <InformationCard title="Semantic Badges & Unrecognized Value Fallbacks">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <PriorityBadge priority="CRITICAL" />
              <PriorityBadge priority="HIGH" />
              <PriorityBadge priority="MEDIUM" />
              <PriorityBadge priority="LOW" />
              <PriorityBadge priority="UNEXPECTED_PRIORITY_X" />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <SeverityBadge severity="CRITICAL" />
              <SeverityBadge severity="MODERATE" />
              <EmergencyIndicator active label="Emergency Flagged" />
              <EmergencyIndicator active={false} />
              <SLAIndicator state="ON_TRACK" remainingLabel="18h left" />
              <SLAIndicator state="AT_RISK" remainingLabel="2h 15m left" />
              <SLAIndicator state="BREACHED" remainingLabel="-4h overdue" />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status="SUBMITTED" />
              <StatusBadge status="IN_REVIEW" />
              <StatusBadge status="CLARIFICATION_REQUESTED" />
              <StatusBadge status="ESCALATED" />
              <StatusBadge status="RESOLVED" />
              <StatusBadge status="UNKNOWN_BACKEND_STATE" />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <DomainBadge domain="CYBERCRIME" subdomain="UPI Fraud" />
              <DomainBadge domain="WOMEN_SAFETY" />
              <DomainBadge domain="CHILD_PROTECTION" />
              <DomainBadge domain="MUNICIPAL_WATER_CUSTOM" />
            </div>
          </div>
        </InformationCard>
      </section>

      {/* 7. Data Table, Search, Filter & Pagination */}
      <section aria-labelledby="sec-table" className="space-y-4">
        <SectionHeader
          title="7. Table Primitives, Search, Filter & Pagination"
          description="Includes fallback rendering for unrecognized domain/priority/status rows."
        />
        <div className="space-y-3 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-4">
          <TableHeader
            title="Demonstration Grievance Queue"
            subtitle="Fictional sample records across multiple domains"
            className="border-b-0 px-0 pt-0"
            actions={
              <>
                <SearchInput
                  value={search}
                  onChange={setSearch}
                  className="w-full sm:w-64"
                />
                <FilterControl
                  label="Domain"
                  value={filterVal}
                  onChange={setFilterVal}
                  options={[
                    { value: 'ALL', label: 'All Domains' },
                    { value: 'CYBERCRIME', label: 'Cybercrime' },
                    { value: 'PROPERTY_THEFT', label: 'Property & Theft' },
                    { value: 'CUSTOM_CIVIC_INFRA', label: 'Custom Fallback' },
                  ]}
                />
              </>
            }
          />
          <DataTable
            caption="Demonstration grievance table"
            columns={columns}
            rows={filteredRows}
            getRowKey={(r) => r.id}
            emptyState={
              <EmptyState
                title="No matching demonstration records"
                description="Clear search or reset domain filter to view sample rows."
              />
            }
          />
          <PaginationControl
            page={page}
            pageSize={10}
            totalItems={filteredRows.length}
            onPageChange={setPage}
          />
        </div>
      </section>

      {/* 8. Loading, 9. Empty, 10. Error & Unavailable States + 11. Dialogs */}
      <section aria-labelledby="sec-states" className="space-y-4">
        <SectionHeader
          title="8. Loading · 9. Empty · 10. Error & Unavailable States · 11. Dialogs"
          description="Explicit feedback patterns and confirmation gates for sensitive actions."
        />
        <ContentGrid columns={2}>
          <LoadingSkeleton lines={3} label="Loading grievance details" />
          <EmptyState
            title="No duplicate candidates detected"
            description="No semantic or temporal matches exceeded the review threshold."
          />
          <ErrorState
            title="Case sync temporarily unavailable"
            description="Unable to reach event stream. Retry or continue offline inspection."
            onRetry={() => {
              setConfirmOutcome('Retry triggered (demo)');
            }}
          />
          <UnavailableState
            title="Resolution Time Prediction"
            badgeText="Unavailable"
            reason="Model availability is UNAVAILABLE until T00–T14 domain calibration completes."
          />
        </ContentGrid>

        <InformationCard title="Modal Dialog & Sensitive Action Confirmation">
          <div className="flex flex-wrap items-center gap-3">
            <Dialog>
              <DialogTrigger asChild>
                <Button variant="secondary">Open Detail Dialog</Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Verify Case Reclassification (Demo)</DialogTitle>
                  <DialogDescription>
                    Confirming a domain change re-evaluates dynamic fields and SLA policy.
                  </DialogDescription>
                </DialogHeader>
                <p className="text-sm text-[var(--cipher-text-secondary)]">
                  Target Domain:{' '}
                  <strong className="text-[var(--cipher-text-primary)]">
                    CYBERCRIME
                  </strong>
                </p>
                <DialogFooter>
                  <Button variant="primary">Acknowledge</Button>
                </DialogFooter>
              </DialogContent>
            </Dialog>

            <Button
              variant="destructive"
              onClick={() => {
                setConfirmOpen(true);
              }}
            >
              Trigger Sensitive Confirmation
            </Button>
            {confirmOutcome ? (
              <span className="text-xs text-[var(--cipher-success)]">
                {confirmOutcome}
              </span>
            ) : null}
          </div>
          <ConfirmationDialog
            open={confirmOpen}
            onOpenChange={setConfirmOpen}
            title="Confirm Emergency Escalation?"
            description="This demonstration dialog verifies that sensitive actions require explicit human confirmation before dispatch."
            confirmLabel="Confirm Escalation"
            destructive
            onConfirm={() => {
              setConfirmOutcome('Confirmed in demonstration dialog');
            }}
          />
        </InformationCard>
      </section>

      {/* 12. Timeline & Audit · 13. Workflow · 14. Evidence · 15. AI · 16. Prediction */}
      <section aria-labelledby="sec-grievance-modules" className="space-y-4">
        <SectionHeader
          title="12. Timeline & Audit · 13. Workflow · 14. Evidence · 15. AI · 16. Prediction"
          description="Case-intelligence building blocks with explicit demonstration and advisory boundaries."
        />
        <ContentGrid columns={2}>
          <InformationCard title="12. Timeline & Audit Event Card">
            <ol className="mb-4">
              <TimelineItem
                title="Grievance Registered"
                timestamp="2026-12-03 09:15 UTC"
                actor="Intake Channel (Web)"
                detail="Assigned canonical ID CIP-DEMO-2026-0042"
              />
              <TimelineItem
                title="Officer Label Verified"
                timestamp="2026-12-03 10:02 UTC"
                actor="Officer A. Deshmukh"
                badge={<StatusBadge status="IN_REVIEW" compact />}
                isLast
              />
            </ol>
            <AuditEventCard
              action="PRIORITY_OVERRIDE"
              actor="Officer A. Deshmukh"
              timestamp="2026-12-03 10:05 UTC"
              decision="ALLOW"
              previousValue="MEDIUM"
              updatedValue="HIGH"
              reason="Senior citizen complainant with repeated attempts (Fictional demo)"
            />
          </InformationCard>

          <InformationCard title="13. Dynamic Workflow & Progress">
            <div className="space-y-3">
              <ProgressIndicator
                label="Case Stage Progress (Demo)"
                completed={2}
                total={4}
              />
              <ol className="space-y-2">
                <WorkflowStep
                  stepNumber={1}
                  title="Intake & PII Masking"
                  status="completed"
                  description="Required domain fields captured."
                />
                <WorkflowStep
                  stepNumber={2}
                  title="Officer Triage & Label Verification"
                  status="active"
                  checkpointNote="Human approval required before inter-unit referral."
                />
                <WorkflowStep
                  stepNumber={3}
                  title="Resolution Proposal & Citizen Confirmation"
                  status="pending"
                />
              </ol>
            </div>
          </InformationCard>

          <InformationCard title="14. Evidence File Cards">
            <div className="space-y-3">
              <EvidenceFileCard
                fileName="demo_txn_receipt_redacted.pdf"
                mediaType="document"
                sizeLabel="412 KB"
                uploadedAt="2026-12-03"
                scanStatus="CLEAN"
                checksumShort="8f2a...91c4"
                ocrSummary="Ref #UTR99201XX · Date 2026-12-02 (Demo OCR extract)"
                onPreview={() => {
                  setConfirmOutcome('Evidence preview requested (demo)');
                }}
              />
              <EvidenceFileCard
                fileName="restricted_safeguarding_attachment.bin"
                mediaType="image"
                sizeLabel="1.8 MB"
                uploadedAt="2026-12-03"
                scanStatus="RESTRICTED"
                restrictedReason="Inline preview blocked without safeguarding workspace clearance."
                onPreview={() => undefined}
              />
            </div>
          </InformationCard>

          <div className="space-y-4">
            <AIRecommendationCard
              title="15. Suggested Next Investigation Step"
              suggestion="Request bank nodal transaction freeze reference and verify merchant KYC jurisdiction."
              rationale="Matched fictional financial-fraud intake pattern; confidence advisory only."
              confidenceLabel="Demo Confidence: 82%"
              isDemo
              onAccept={() => {
                setConfirmOutcome('Recommendation accepted (demo)');
              }}
              onDismiss={() => {
                setConfirmOutcome('Recommendation dismissed (demo)');
              }}
            />

            <InformationCard
              title="16. Prediction Availability States"
              headerAction={<ConfidenceIndicator score={0.82} label="Demo Confidence" />}
            >
              <div className="flex flex-wrap gap-2">
                <PredictionAvailabilityIndicator availability="AVAILABLE" isDemo />
                <PredictionAvailabilityIndicator availability="LIMITED" isDemo />
                <PredictionAvailabilityIndicator availability="UNAVAILABLE" />
              </div>
              <p className="mt-2 text-xs text-[var(--cipher-text-secondary)]">
                Live predictions remain UNAVAILABLE until empirical models pass T10–T11
                domain validation.
              </p>
            </InformationCard>
          </div>
        </ContentGrid>
      </section>

      {/* 17. Responsive Layout & Chart Foundation + 18. Sensitive Data Masking */}
      <section aria-labelledby="sec-masking" className="space-y-4">
        <SectionHeader
          title="17. Chart Foundation & Responsive Grid · 18. Sensitive Data Masking"
          description="Recharts-ready container tokens and server-side PII masking placeholders."
        />
        <ContentGrid columns={2}>
          <ChartContainer
            title="Domain Volume Baseline (Chart Foundation Demo)"
            description="Semantic series colors ready for Recharts integration in D07/D08."
            accessibleDescription="Bar representation showing fictional sample volumes across Cybercrime, General Intake, and Property domains."
            headerAction={<BarChart3 className="h-4 w-4 text-[var(--cipher-info)]" />}
            legend={[
              { label: 'Cybercrime', value: '64%', colorToken: chartTokens.series[0] },
              {
                label: 'General Intake',
                value: '22%',
                colorToken: chartTokens.series[1],
              },
              {
                label: 'Property & Theft',
                value: '14%',
                colorToken: chartTokens.series[2],
              },
            ]}
          >
            <div className="space-y-2 py-2">
              {[
                { label: 'Cybercrime', pct: 64, color: chartTokens.series[0] },
                { label: 'General Intake', pct: 22, color: chartTokens.series[1] },
                { label: 'Property & Theft', pct: 14, color: chartTokens.series[2] },
              ].map((bar) => (
                <div key={bar.label} className="flex items-center gap-3">
                  <span className="w-28 truncate text-xs text-[var(--cipher-text-secondary)]">
                    {bar.label}
                  </span>
                  <div className="h-3 flex-1 rounded-[2px] bg-[var(--cipher-surface-elevated)]">
                    <div
                      className="h-full rounded-[2px]"
                      style={{ width: `${String(bar.pct)}%`, backgroundColor: bar.color }}
                    />
                  </div>
                  <span className="w-9 text-right tabular-nums text-xs text-[var(--cipher-text-primary)]">
                    {bar.pct}%
                  </span>
                </div>
              ))}
            </div>
          </ChartContainer>

          <InformationCard
            title="18. Sensitive Information Masking & Assignment"
            headerAction={
              <AssignmentIndicator
                department="Cyber Financial Cell"
                officerName="Insp. R. Kulkarni"
              />
            }
          >
            <div className="space-y-3">
              <SensitiveDataPlaceholder
                fieldLabel="Complainant Contact (Demo)"
                maskedPreview="+91 ••••• •4821"
                reason={
                  revealRequested
                    ? 'Audit prompt simulated — real reveal requires backend ABAC authorization (D04/D07).'
                    : 'Masked server-side per workspace PII policy'
                }
                onRequestReveal={() => {
                  setRevealRequested(true);
                }}
              />
              <SensitiveDataPlaceholder
                fieldLabel="Account / UTR Reference (Demo)"
                maskedPreview="UTR-••••-••••-7721"
                reason="Restricted financial identifier (MASK_ACCOUNT_AND_TXN_IDS)"
              />
              <div className="flex items-center gap-2 text-xs text-[var(--cipher-text-secondary)]">
                <Activity
                  className="h-3.5 w-3.5 text-[var(--cipher-info)]"
                  aria-hidden="true"
                />
                <span>
                  Responsive grid collapses 4 → 2 → 1 columns below lg/sm breakpoints.
                </span>
              </div>
            </div>
          </InformationCard>
        </ContentGrid>
      </section>
    </PageContainer>
  );
}
