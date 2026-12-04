import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from app.schemas.auth import AdministratorIdentity
from app.schemas.config_engine import GrievanceLifecycleEventRecord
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
    classification_status: str = "CLASSIFIED"
    config_id: str | None = None
    config_version: str = "1.1.0"
    workflow_stage_id: str = "STAGE_INTAKE"
    dynamic_fields: dict[str, Any] = field(default_factory=dict)
    is_demo: bool = True
    demo_provenance: str = "CIPHER_D05_DEV_FIXTURE"
    classified_at: datetime | None = None
    first_assigned_at: datetime | None = None
    first_resolved_at: datetime | None = None
    verified_closed_at: datetime | None = None
    reopened_at: datetime | None = None
    version: int = 1
    timeline: list[CaseTimelineEvent] = field(default_factory=list)
    lifecycle_events: list[GrievanceLifecycleEventRecord] = field(default_factory=list)


class VersionConflictError(Exception):
    """Raised when an optimistic concurrency update detects a stale grievance version."""


class GrievanceRepository(Protocol):
    """Repository interface shared across mock storage and PostgreSQL storage."""

    def list_all(self) -> list[StoredGrievance]: ...

    def list_authorized(
        self,
        *,
        actor: AdministratorIdentity,
        search: str | None = None,
        domain: str | None = None,
        status_filter: str | None = None,
        priority: str | None = None,
        emergency_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[StoredGrievance], int]: ...

    def get_by_id(self, grievance_id: str) -> StoredGrievance | None: ...

    def get_timeline(self, grievance_id: str) -> list[CaseTimelineEvent]: ...

    def get_lifecycle_events(
        self, grievance_id: str
    ) -> list[GrievanceLifecycleEventRecord]: ...

    def update_status(
        self,
        *,
        grievance_id: str,
        new_status: KnownStatusLiteral,
        updated_at: datetime,
        event: CaseTimelineEvent,
        lifecycle_event: GrievanceLifecycleEventRecord | None = None,
        expected_version: int | None = None,
    ) -> StoredGrievance: ...

    def update_dynamic_fields(
        self,
        *,
        grievance_id: str,
        dynamic_fields: dict[str, Any],
        updated_at: datetime,
        event: CaseTimelineEvent,
        expected_version: int | None = None,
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
            config_id="CASE_CYBER_FINANCIAL_FRAUD",
            workflow_stage_id="STAGE_NODAL_FREEZE",
            dynamic_fields={
                "fraud_channel": "UPI",
                "reported_loss_inr": 42500.0,
                "disputed_txn_count": 3,
                "transaction_ref": "UTR-DEMO-9081",
                "freeze_requested": True,
                "verified_recovered_inr": 15000.0,
                "nodal_coordination_note": "Demo PSP lien request logged.",
            },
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
            config_id="CASE_CYBER_FINANCIAL_FRAUD",
            workflow_stage_id="STAGE_INTAKE",
            dynamic_fields={
                "fraud_channel": "Debit/Credit Card",
                "reported_loss_inr": 12000.0,
                "freeze_requested": False,
            },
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
            config_id="CASE_CYBER_IDENTITY_THEFT",
            workflow_stage_id="STAGE_PLATFORM_NOTICE",
            dynamic_fields={
                "impersonated_platform": "SocialMesh Demo",
                "suspect_handle_or_url": "@civic_demo_fake",
                "affected_identity_docs": ["Social Profile", "Business Branding"],
                "account_takeover_confirmed": True,
                "takedown_notice_ref": "TD-DEMO-051",
                "incident_detected_date": "2026-12-01",
            },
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
            config_id="CASE_CYBER_SECURITY_ATTACKS",
            workflow_stage_id="STAGE_LOG_PRESERVATION",
            dynamic_fields={
                "target_asset_type": "Public Portal",
                "attack_vector": "Credential Stuffing",
                "affected_endpoints_count": 140,
                "cvss_severity_score": 7.8,
                "containment_active": True,
                "cert_incident_ref": "CERT-DEMO-060",
            },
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
            config_id="CASE_CYBER_HARASSMENT_SOCIAL",
            workflow_stage_id="STAGE_THREAT_SCREEN",
            dynamic_fields={
                "platform_name": "CommunityGram Demo",
                "immediate_threat_flag": False,
                "abusive_handles_count": 4,
            },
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
            config_id="CASE_CYBER_OTHER_DEFAULT",
            workflow_stage_id="STAGE_RESOLUTION",
            dynamic_fields={
                "digital_channel": "Classifieds Demo",
                "takedown_confirmed": True,
                "review_timestamp_utc": "2026-12-02T01:00:00Z",
            },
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
            config_id="CASE_CYBER_FINANCIAL_FRAUD",
            workflow_stage_id="STAGE_INTAKE",
            dynamic_fields={
                "fraud_channel": "E-Wallet",
                "reported_loss_inr": 19800.0,
                "freeze_requested": False,
            },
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
            config_id="CASE_WOMEN_SAFETY",
            workflow_stage_id="STAGE_PROTECTION_ACTION",
            dynamic_fields={
                "confidentiality_requested": True,
                "support_referral_status": "Referred",
                "safeguarding_notes": "Restricted cell protection review underway.",
            },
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
            config_id="CASE_CHILD_PROTECTION",
            workflow_stage_id="STAGE_SAFEGUARD_HOLD",
            dynamic_fields={
                "tipline_source_ref": "TIPLINE-DEMO-092",
                "safeguarding_liaison_status": "Pending Specialist Review",
            },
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
            config_id="CASE_SENSITIVE_CONTENT_REVIEW",
            workflow_stage_id="STAGE_SPECIALIST_REVIEW",
            dynamic_fields={
                "preservation_notice_sent": True,
                "specialist_review_note": "Priority specialist takedown review.",
            },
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
            config_id="CASE_GENERAL_PROPERTY",
            workflow_stage_id="STAGE_TRANSIT_RECOVERY",
            dynamic_fields={
                "asset_category": "Transit Locker Item",
                "serial_or_imei_ref": "ASSET-DEMO-110",
                "estimated_item_value_inr": 28000.0,
                "cctv_available": True,
                "location_notes": "Terminal 2 CCTV timestamp matched.",
            },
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
            classification_status="AMBIGUOUS",
            config_id=None,
            workflow_stage_id="STAGE_FALLBACK_TRIAGE",
            dynamic_fields={
                "proposed_domain_hint": "CYBERCRIME",
                "requires_manual_reclassification": True,
                "triage_notes": "Awaiting manual domain routing confirmation.",
            },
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
    for fixture in fixtures:
        fixture.classified_at = fixture.submitted_at
        if fixture.assigned_officer_id:
            fixture.first_assigned_at = fixture.submitted_at + timedelta(hours=1)
        if fixture.status == "RESOLVED":
            fixture.first_resolved_at = fixture.updated_at
        if fixture.status == "CLOSED":
            fixture.verified_closed_at = fixture.updated_at
        if fixture.status == "REOPENED":
            fixture.reopened_at = fixture.updated_at

        fixture.lifecycle_events.append(
            GrievanceLifecycleEventRecord(
                lifecycle_event_id=f"lce_{fixture.grievance_id.lower()}_reg",
                grievance_id=fixture.grievance_id,
                event_kind="REGISTERED",
                case_status_at_observation="SUBMITTED",
                workflow_stage_id=fixture.workflow_stage_id,
                occurred_at=fixture.submitted_at,
                observed_at=fixture.submitted_at,
                actor_id="system_intake",
                actor_role="SYSTEM",
                provenance="DEMO_SIMULATION",
                is_training_eligible=False,
                notes="Fictional demonstration intake registration timestamp.",
            )
        )
        fixture.lifecycle_events.append(
            GrievanceLifecycleEventRecord(
                lifecycle_event_id=f"lce_{fixture.grievance_id.lower()}_cls",
                grievance_id=fixture.grievance_id,
                event_kind="CLASSIFIED",
                case_status_at_observation=fixture.status,
                workflow_stage_id=fixture.workflow_stage_id,
                occurred_at=fixture.classified_at,
                observed_at=fixture.classified_at,
                actor_id="system_intake",
                actor_role="SYSTEM",
                provenance="DEMO_SIMULATION",
                is_training_eligible=False,
                notes=f"Demo classification status: {fixture.classification_status}.",
            )
        )
    return fixtures


class InMemoryMockGrievanceRepository:
    """Deterministic mock repository backing isolated tests and offline development."""

    def __init__(self) -> None:
        self._items: dict[str, StoredGrievance] = {
            item.grievance_id: item for item in _build_seed_grievances()
        }

    def list_all(self) -> list[StoredGrievance]:
        return list(self._items.values())

    def list_authorized(
        self,
        *,
        actor: AdministratorIdentity,
        search: str | None = None,
        domain: str | None = None,
        status_filter: str | None = None,
        priority: str | None = None,
        emergency_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[StoredGrievance], int]:
        from app.core.authz import can_actor_access_grievance

        priority_order = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}
        search_lower = search.strip().lower() if search else ""
        filtered: list[StoredGrievance] = []
        for item in self._items.values():
            if not can_actor_access_grievance(actor, item)[0]:
                continue
            if domain and item.domain_id != domain:
                continue
            if status_filter and item.status != status_filter:
                continue
            if priority and item.priority != priority:
                continue
            if emergency_only and not item.is_emergency:
                continue
            if search_lower:
                haystack = (
                    f"{item.grievance_id} {item.title} {item.category_label} "
                    f"{item.domain_label} {item.jurisdiction_label}"
                ).lower()
                if search_lower not in haystack:
                    continue
            filtered.append(item)

        filtered.sort(
            key=lambda item: (
                not item.is_emergency,
                priority_order.get(item.priority, 99),
                -item.updated_at.timestamp(),
            )
        )
        total = len(filtered)
        start = (page - 1) * page_size
        return filtered[start : start + page_size], total

    def get_by_id(self, grievance_id: str) -> StoredGrievance | None:
        return self._items.get(grievance_id)

    def get_timeline(self, grievance_id: str) -> list[CaseTimelineEvent]:
        item = self._items.get(grievance_id)
        if item is None:
            return []
        return sorted(item.timeline, key=lambda evt: evt.created_at, reverse=True)

    def get_lifecycle_events(self, grievance_id: str) -> list[GrievanceLifecycleEventRecord]:
        item = self._items.get(grievance_id)
        if item is None:
            return []
        return sorted(item.lifecycle_events, key=lambda evt: evt.occurred_at)

    def update_status(
        self,
        *,
        grievance_id: str,
        new_status: KnownStatusLiteral,
        updated_at: datetime,
        event: CaseTimelineEvent,
        lifecycle_event: GrievanceLifecycleEventRecord | None = None,
        expected_version: int | None = None,
    ) -> StoredGrievance:
        item = self._items[grievance_id]
        if expected_version is not None and item.version != expected_version:
            raise VersionConflictError(
                f"Expected version {expected_version}, found {item.version}."
            )
        item.status = new_status
        item.updated_at = updated_at
        if new_status == "RESOLVED" and item.first_resolved_at is None:
            item.first_resolved_at = updated_at
        elif new_status == "CLOSED":
            item.verified_closed_at = updated_at
        elif new_status == "REOPENED":
            item.reopened_at = updated_at
        item.version += 1
        item.timeline.append(event)
        if lifecycle_event is not None:
            item.lifecycle_events.append(lifecycle_event)
        return item

    def update_dynamic_fields(
        self,
        *,
        grievance_id: str,
        dynamic_fields: dict[str, Any],
        updated_at: datetime,
        event: CaseTimelineEvent,
        expected_version: int | None = None,
    ) -> StoredGrievance:
        item = self._items[grievance_id]
        if expected_version is not None and item.version != expected_version:
            raise VersionConflictError(
                f"Expected version {expected_version}, found {item.version}."
            )
        item.dynamic_fields = dict(dynamic_fields)
        item.updated_at = updated_at
        item.version += 1
        item.timeline.append(event)
        return item


def build_timeline_event_id() -> str:
    return f"evt_{uuid.uuid4().hex[:14]}"


def build_lifecycle_event_id() -> str:
    return f"lce_{uuid.uuid4().hex[:14]}"
