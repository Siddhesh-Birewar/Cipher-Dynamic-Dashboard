import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Protocol

from app.schemas.grievance import (
    CaseTimelineEvent,
    KnownStatusLiteral,
    PredictionStatusModel,
    PriorityLiteral,
    SeverityLiteral,
    SlaStateLiteral,
)


@dataclass(slots=True)
class StoredGrievance:
    """Internal repository model shared cleanly across Dashboard A and Dashboard B."""

    grievance_id: str
    case_reference: str
    title: str
    summary: str
    domain_id: str
    domain_label: str
    category_id: str
    category_label: str
    workspace_id: str
    status: KnownStatusLiteral
    priority: PriorityLiteral
    severity: SeverityLiteral
    is_emergency: bool
    is_restricted: bool
    jurisdiction_id: str
    jurisdiction_label: str
    department_id: str
    citizen_contact_masked: str
    incident_location_label: str
    intake_channel: str
    evidence_count: int
    assigned_officer_id: str | None
    assigned_officer_name: str | None
    sla_state: SlaStateLiteral
    sla_remaining_hours: int
    submitted_at: datetime
    updated_at: datetime
    prediction_status: PredictionStatusModel
    optional_fields_notes: str | None = None
    classification_confidence_note: str | None = None
    version: int = 1
    timeline: list[CaseTimelineEvent] = field(default_factory=list)


class GrievanceRepository(Protocol):
    """Repository interface shared across mock D04 storage and future PostgreSQL storage."""

    def list_all(self) -> list[StoredGrievance]: ...

    def get_by_id(self, grievance_id: str) -> StoredGrievance | None: ...

    def get_timeline(self, grievance_id: str) -> list[CaseTimelineEvent]: ...

    def append_timeline_event(
        self, grievance_id: str, event: CaseTimelineEvent
    ) -> CaseTimelineEvent: ...

    def update_status(
        self,
        *,
        grievance_id: str,
        new_status: KnownStatusLiteral,
        updated_at: datetime,
        event: CaseTimelineEvent,
    ) -> StoredGrievance: ...


def _build_seed_grievances() -> list[StoredGrievance]:
    """Deterministic fictional demo fixtures covering all frozen domains and edge cases."""
    base = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    flag_disabled_pred = PredictionStatusModel(
        available=False,
        status="DISABLED_BY_FEATURE_FLAG",
        reason=(
            "Resolution-time prediction is disabled by frozen v1_feature_flags.json "
            "(enable_resolution_time_prediction=false) pending validation."
        ),
    )
    unavailable_pred = PredictionStatusModel(
        available=False,
        status="UNAVAILABLE",
        reason="No validated prediction artifact is available for this category.",
    )

    def evt(
        gid: str,
        idx: int,
        hours_offset: int,
        event_type: str,
        title: str,
        desc: str,
        actor_id: str = "system_intake",
        actor_name: str = "CIPHER Intake Router",
        actor_role: str = "SYSTEM",
    ) -> CaseTimelineEvent:
        return CaseTimelineEvent(
            event_id=f"evt_{gid.lower()}_{idx}",
            grievance_id=gid,
            event_type=event_type,
            title=title,
            description=desc,
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            created_at=base + timedelta(hours=hours_offset),
        )

    fixtures: list[StoredGrievance] = [
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0042",
            case_reference="CIP-DEMO-2026-0042",
            title="Unauthorized UPI Collect Request Fraud (Demo Bank Ref 9081)",
            summary=(
                "Fictional complainant reported multiple unauthorized UPI debit "
                "authorizations totalling masked amount INR 42,500 via spoofed KYC SMS."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_FINANCIAL_FRAUD",
            category_label="Online Financial Fraud",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="IN_REVIEW",
            priority="P1",
            severity="CRITICAL",
            is_emergency=True,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-FIN-FRAUD",
            citizen_contact_masked="Citizen-Demo-0042 (+91-XXXX-XX4201)",
            incident_location_label="District-01 · Sector 7 (Approximate)",
            intake_channel="Web Portal",
            evidence_count=3,
            assigned_officer_id="actor_dev_fin_fraud_officer",
            assigned_officer_name="M. Joshi",
            sla_state="AT_RISK",
            sla_remaining_hours=4,
            submitted_at=base,
            updated_at=base + timedelta(hours=6),
            prediction_status=flag_disabled_pred,
            optional_fields_notes="Fictional PSP freeze reference DEMO-NPCI-42 attached.",
            classification_confidence_note=(
                "Matched CYBER_FINANCIAL_FRAUD (frozen taxonomy v1)."
            ),
            timeline=[
                evt(
                    "CIP-DEMO-2026-0042",
                    1,
                    0,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Fictional grievance registered via Citizen Web Portal.",
                ),
                evt(
                    "CIP-DEMO-2026-0042",
                    2,
                    2,
                    "CASE_ASSIGNED",
                    "Assigned to Financial Fraud Unit",
                    "Routed to M. Joshi (Financial Fraud Investigator).",
                    actor_id="actor_dev_cyber_admin",
                    actor_name="R. Kulkarni",
                    actor_role="ROLE_CYBER_SUPERVISOR",
                ),
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0043",
            case_reference="CIP-DEMO-2026-0043",
            title="Fake Courier Payment Link Card Skimming Attempt",
            summary=(
                "Fictional citizen reported phishing payment URL requesting card CVV "
                "verification for a stalled parcel delivery."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_FINANCIAL_FRAUD",
            category_label="Online Financial Fraud",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="SUBMITTED",
            priority="P2",
            severity="HIGH",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-FIN-FRAUD",
            citizen_contact_masked="Citizen-Demo-0043 (+91-XXXX-XX4308)",
            incident_location_label="District-01 · Ward 12",
            intake_channel="Helpline 1930",
            evidence_count=1,
            assigned_officer_id=None,
            assigned_officer_name=None,
            sla_state="ON_TRACK",
            sla_remaining_hours=18,
            submitted_at=base + timedelta(hours=4),
            updated_at=base + timedelta(hours=4),
            prediction_status=flag_disabled_pred,
            optional_fields_notes="UTR/Transaction ID intentionally absent in demo fixture.",
            timeline=[
                evt(
                    "CIP-DEMO-2026-0043",
                    1,
                    4,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Awaiting officer assignment in Financial Fraud intake queue.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0051",
            case_reference="CIP-DEMO-2026-0051",
            title="Social Profile Impersonation & Lookalike Account Fraud",
            summary=(
                "Fictional report of an unauthorized social media handle mimicking a "
                "local civic official to solicit donations."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_IDENTITY_THEFT",
            category_label="Identity Theft & Impersonation",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="ASSIGNED",
            priority="P2",
            severity="HIGH",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-CELL",
            citizen_contact_masked="Citizen-Demo-0051 (+91-XXXX-XX5112)",
            incident_location_label="District-01 · Civic Zone",
            intake_channel="Web Portal",
            evidence_count=2,
            assigned_officer_id="actor_dev_cyber_admin",
            assigned_officer_name="R. Kulkarni",
            sla_state="ON_TRACK",
            sla_remaining_hours=26,
            submitted_at=base + timedelta(hours=8),
            updated_at=base + timedelta(hours=10),
            prediction_status=flag_disabled_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0051",
                    1,
                    8,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Impersonation URL screenshot hashes recorded.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0060",
            case_reference="CIP-DEMO-2026-0060",
            title="Municipal Clinic Portal Credential Stuffing Incident",
            summary=(
                "Fictional unauthorized login spike against a community clinic "
                "appointment portal causing temporary account lockouts."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_SECURITY_ATTACKS",
            category_label="Cybersecurity & Account Attacks",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="ESCALATED",
            priority="P1",
            severity="CRITICAL",
            is_emergency=True,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-CELL",
            citizen_contact_masked="Clinic-Admin-Demo-0060 (+91-XXXX-XX6015)",
            incident_location_label="District-01 · Central Hub",
            intake_channel="CERT Escalation",
            evidence_count=4,
            assigned_officer_id="actor_dev_cyber_admin",
            assigned_officer_name="R. Kulkarni",
            sla_state="BREACHED",
            sla_remaining_hours=-3,
            submitted_at=base - timedelta(hours=20),
            updated_at=base + timedelta(hours=12),
            prediction_status=flag_disabled_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0060",
                    1,
                    -20,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Incident logs packaged for Cybercrime Cell triage.",
                ),
                evt(
                    "CIP-DEMO-2026-0060",
                    2,
                    12,
                    "STATUS_CHANGED",
                    "Escalated for CERT Review",
                    "Marked emergency due to public service disruption.",
                    actor_id="actor_dev_district_admin",
                    actor_name="A. Deshmukh",
                    actor_role="ROLE_DISTRICT_ADMIN",
                ),
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0065",
            case_reference="CIP-DEMO-2026-0065",
            title="Coordinated Defamatory Messaging Across Community Groups",
            summary=(
                "Fictional harassment complaint involving repeated anonymous threats across "
                "messaging channels; human review recommended."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_HARASSMENT_SOCIAL",
            category_label="Online Harassment & Social Media Abuse",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="CLARIFICATION_REQUESTED",
            priority="P3",
            severity="MEDIUM",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-CELL",
            citizen_contact_masked="Citizen-Demo-0065 (+91-XXXX-XX6590)",
            incident_location_label="District-01 · South Market",
            intake_channel="Web Portal",
            evidence_count=2,
            assigned_officer_id=None,
            assigned_officer_name=None,
            sla_state="AT_RISK",
            sla_remaining_hours=6,
            submitted_at=base + timedelta(hours=1),
            updated_at=base + timedelta(hours=14),
            prediction_status=flag_disabled_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0065",
                    1,
                    1,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Citizen requested follow-up confirmation on message timestamps.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0071",
            case_reference="CIP-DEMO-2026-0071",
            title="Unlicensed Digital Classifieds Listing Dispute",
            summary=(
                "Fictional complaint regarding deceptive electronics listing resolved "
                "via platform takedown confirmation."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_OTHER",
            category_label="Other Cybercrime",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="RESOLVED",
            priority="P4",
            severity="LOW",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-CELL",
            citizen_contact_masked="Citizen-Demo-0071 (+91-XXXX-XX7104)",
            incident_location_label="District-01 · West Extension",
            intake_channel="Web Portal",
            evidence_count=1,
            assigned_officer_id="actor_dev_cyber_admin",
            assigned_officer_name="R. Kulkarni",
            sla_state="ON_TRACK",
            sla_remaining_hours=40,
            submitted_at=base - timedelta(days=2),
            updated_at=base + timedelta(hours=16),
            prediction_status=flag_disabled_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0071",
                    1,
                    -40,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Initial classifieds complaint registered.",
                ),
                evt(
                    "CIP-DEMO-2026-0071",
                    2,
                    16,
                    "STATUS_CHANGED",
                    "Marked Resolved",
                    "Marketplace confirmed listing deactivation.",
                    actor_id="actor_dev_cyber_admin",
                    actor_name="R. Kulkarni",
                    actor_role="ROLE_CYBER_SUPERVISOR",
                ),
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0078",
            case_reference="CIP-DEMO-2026-0078",
            title="District-02 Cross-Jurisdiction Wallet Mule Alert",
            summary=(
                "Fictional financial fraud report originating in District-02 involving rapid "
                "prepaid wallet transfers; included to enforce jurisdiction scoping."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_FINANCIAL_FRAUD",
            category_label="Online Financial Fraud",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="TRIAGE",
            priority="P2",
            severity="HIGH",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-02",
            jurisdiction_label="District-02 Riverfront",
            department_id="DEPT-CYBER-FIN-FRAUD",
            citizen_contact_masked="Citizen-Demo-0078 (+91-XXXX-XX7811)",
            incident_location_label="District-02 · Station Road",
            intake_channel="Helpline 1930",
            evidence_count=2,
            assigned_officer_id="actor_dev_fin_fraud_officer",
            assigned_officer_name="M. Joshi",
            sla_state="ON_TRACK",
            sla_remaining_hours=20,
            submitted_at=base + timedelta(hours=9),
            updated_at=base + timedelta(hours=9),
            prediction_status=flag_disabled_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0078",
                    1,
                    9,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Routed to cross-district financial fraud specialist queue.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0084",
            case_reference="CIP-DEMO-2026-0084",
            title="Restricted Women Safety Online Stalking Escalation",
            summary=(
                "Restricted special-cell demo case involving targeted online stalking and "
                "doxxing threats; visible only to Women Safety cleared officers."
            ),
            domain_id="WOMEN_SAFETY",
            domain_label="Women Safety",
            category_id="RESTRICTED_WOMEN_HARASSMENT_ONLINE",
            category_label="Restricted Women Safety Online Harassment",
            workspace_id="WOMEN_SAFETY",
            status="IN_REVIEW",
            priority="P1",
            severity="CRITICAL",
            is_emergency=True,
            is_restricted=True,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-WOMEN-SAFETY",
            citizen_contact_masked="Protected-Survivor-0084 (Masked)",
            incident_location_label="District-01 · Redacted Special Cell",
            intake_channel="Special Cell Helpline",
            evidence_count=3,
            assigned_officer_id="actor_dev_women_safety_officer",
            assigned_officer_name="S. Nair",
            sla_state="AT_RISK",
            sla_remaining_hours=2,
            submitted_at=base + timedelta(hours=5),
            updated_at=base + timedelta(hours=7),
            prediction_status=unavailable_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0084",
                    1,
                    5,
                    "CASE_SUBMITTED",
                    "Restricted Intake Logged",
                    "Protected record isolated inside WOMEN_SAFETY workspace.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0092",
            case_reference="CIP-DEMO-2026-0092",
            title="Restricted Child Safeguarding Priority Alert (Zero Preview)",
            summary=(
                "Restricted POCSO/IT Act Sec 67B safeguarding demo case requiring strict "
                "child-protection clearance; evidence preview permanently disabled in D04."
            ),
            domain_id="CHILD_PROTECTION",
            domain_label="Child Protection",
            category_id="RESTRICTED_CSAM",
            category_label="Restricted Child Safeguarding (CSAM)",
            workspace_id="CHILD_PROTECTION",
            status="ESCALATED",
            priority="P1",
            severity="CRITICAL",
            is_emergency=True,
            is_restricted=True,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CHILD-PROTECTION",
            citizen_contact_masked="Protected-Minor-Guard-0092 (Masked)",
            incident_location_label="District-01 · Redacted Safeguarding Cell",
            intake_channel="Mandatory Cyber Tipline",
            evidence_count=0,
            assigned_officer_id="actor_dev_child_protection_officer",
            assigned_officer_name="K. Verma",
            sla_state="AT_RISK",
            sla_remaining_hours=1,
            submitted_at=base + timedelta(hours=11),
            updated_at=base + timedelta(hours=11),
            prediction_status=unavailable_pred,
            optional_fields_notes="Evidence previews disabled per 09_child_protection policy.",
            timeline=[
                evt(
                    "CIP-DEMO-2026-0092",
                    1,
                    11,
                    "CASE_SUBMITTED",
                    "Safeguarding Alert Created",
                    "Mandatory human review initiated under Child Protection clearance.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0099",
            case_reference="CIP-DEMO-2026-0099",
            title="Restricted Non-Consensual Content Takedown Review",
            summary=(
                "Restricted specialist queue case requiring urgent platform preservation and "
                "sensitive content review clearance."
            ),
            domain_id="WOMEN_SAFETY",
            domain_label="Women Safety",
            category_id="RESTRICTED_ONLINE_SEXUAL_ABUSE",
            category_label="Restricted Online Sexual Abuse",
            workspace_id="SENSITIVE_CONTENT_REVIEW",
            status="IN_REVIEW",
            priority="P1",
            severity="HIGH",
            is_emergency=True,
            is_restricted=True,
            jurisdiction_id="DIST-02",
            jurisdiction_label="District-02 Riverfront",
            department_id="DEPT-SENSITIVE-REVIEW",
            citizen_contact_masked="Protected-Reporter-0099 (Masked)",
            incident_location_label="District-02 · Redacted Specialist Queue",
            intake_channel="Special Cell Intake",
            evidence_count=2,
            assigned_officer_id="actor_dev_sensitive_reviewer",
            assigned_officer_name="N. Iyer",
            sla_state="ON_TRACK",
            sla_remaining_hours=10,
            submitted_at=base + timedelta(hours=13),
            updated_at=base + timedelta(hours=13),
            prediction_status=unavailable_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0099",
                    1,
                    13,
                    "CASE_SUBMITTED",
                    "Restricted Specialist Intake",
                    "Assigned to Sensitive Content Review Cell for human oversight.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0110",
            case_reference="CIP-DEMO-2026-0110",
            title="Reopened Commuter Locker Device Theft Complaint",
            summary=(
                "Fictional property & theft grievance reopened after serial identifier "
                "verification from municipal transit counter."
            ),
            domain_id="PROPERTY_THEFT",
            domain_label="Property & Theft",
            category_id="PROPERTY_THEFT_OTHER",
            category_label="Property & Physical Theft",
            workspace_id="GENERAL_GRIEVANCES",
            status="REOPENED",
            priority="P3",
            severity="MEDIUM",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-GENERAL-TRIAGE",
            citizen_contact_masked="Citizen-Demo-0110 (+91-XXXX-XX1105)",
            incident_location_label="District-01 · Transit Terminal 2",
            intake_channel="Walk-In Counter",
            evidence_count=1,
            assigned_officer_id="actor_dev_general_admin",
            assigned_officer_name="P. Gokhale",
            sla_state="ON_TRACK",
            sla_remaining_hours=32,
            submitted_at=base - timedelta(days=5),
            updated_at=base + timedelta(hours=15),
            prediction_status=unavailable_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0110",
                    1,
                    -100,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Initial property loss complaint filed.",
                ),
                evt(
                    "CIP-DEMO-2026-0110",
                    2,
                    15,
                    "STATUS_CHANGED",
                    "Case Reopened",
                    "Reopened following CCTV timestamp match at Transit Terminal 2.",
                    actor_id="actor_dev_general_admin",
                    actor_name="P. Gokhale",
                    actor_role="ROLE_INTAKE_TRIAGE_OFFICER",
                ),
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0115",
            case_reference="CIP-DEMO-2026-0115",
            title="Ambiguous Cross-Channel Account Lockout Submission",
            summary=(
                "Fictional unassigned intake case with ambiguous wording spanning "
                "utility billing and email lockout; pending human triage classification."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="UNCLASSIFIED",
            category_label="Unclassified / Ambiguous Intake",
            workspace_id="GENERAL_GRIEVANCES",
            status="TRIAGE",
            priority="P4",
            severity="UNKNOWN",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-GENERAL-TRIAGE",
            citizen_contact_masked="Citizen-Demo-0115 (+91-XXXX-XX1159)",
            incident_location_label="District-01 · Unspecified",
            intake_channel="Email Intake",
            evidence_count=0,
            assigned_officer_id=None,
            assigned_officer_name=None,
            sla_state="ON_TRACK",
            sla_remaining_hours=44,
            submitted_at=base + timedelta(hours=17),
            updated_at=base + timedelta(hours=17),
            prediction_status=unavailable_pred,
            optional_fields_notes="No supporting attachments or device telemetry supplied.",
            classification_confidence_note=(
                "Ambiguous intake description; automated taxonomy assignment deferred."
            ),
            timeline=[
                evt(
                    "CIP-DEMO-2026-0115",
                    1,
                    17,
                    "CASE_SUBMITTED",
                    "Intake Queued for Classification",
                    "Held in GENERAL_GRIEVANCES triage desk for manual domain routing.",
                )
            ],
        ),
    ]
    return fixtures


class InMemoryMockGrievanceRepository:
    """Deterministic mock repository backing D04 endpoints until PostgreSQL CRUD lands."""

    def __init__(self) -> None:
        self._items: dict[str, StoredGrievance] = {
            item.grievance_id: item for item in _build_seed_grievances()
        }

    def list_all(self) -> list[StoredGrievance]:
        return list(self._items.values())

    def get_by_id(self, grievance_id: str) -> StoredGrievance | None:
        return self._items.get(grievance_id)

    def get_timeline(self, grievance_id: str) -> list[CaseTimelineEvent]:
        item = self._items.get(grievance_id)
        if item is None:
            return []
        return sorted(item.timeline, key=lambda evt: evt.created_at, reverse=True)

    def append_timeline_event(
        self, grievance_id: str, event: CaseTimelineEvent
    ) -> CaseTimelineEvent:
        item = self._items[grievance_id]
        item.timeline.append(event)
        return event

    def update_status(
        self,
        *,
        grievance_id: str,
        new_status: KnownStatusLiteral,
        updated_at: datetime,
        event: CaseTimelineEvent,
    ) -> StoredGrievance:
        item = self._items[grievance_id]
        item.status = new_status
        item.updated_at = updated_at
        item.version += 1
        item.timeline.append(event)
        return item


def build_timeline_event_id() -> str:
    return f"evt_{uuid.uuid4().hex[:14]}"
