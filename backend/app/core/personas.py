from dataclasses import dataclass

from app.schemas.auth import (
    AdministratorIdentity,
    DevelopmentPersonaOption,
    PermissionSummary,
)


@dataclass(frozen=True, slots=True)
class PersonaDefinition:
    """Server-authoritative definition for a fictional CIPHER development persona."""

    persona_id: str
    actor_id: str
    display_name: str
    role_label: str
    roles: tuple[str, ...]
    department_id: str
    department_name: str
    workspace_ids: tuple[str, ...]
    allowed_domains: tuple[str, ...]
    allowed_categories: tuple[str, ...]
    jurisdiction_scopes: tuple[str, ...]
    sensitive_clearance: bool
    is_active: bool
    summary: str
    permissions: PermissionSummary

    def to_identity(self) -> AdministratorIdentity:
        return AdministratorIdentity(
            actor_id=self.actor_id,
            persona_id=self.persona_id,
            display_name=self.display_name,
            role_label=self.role_label,
            roles=list(self.roles),
            department_id=self.department_id,
            department_name=self.department_name,
            workspace_ids=list(self.workspace_ids),
            allowed_domains=list(self.allowed_domains),
            allowed_categories=list(self.allowed_categories),
            jurisdiction_scopes=list(self.jurisdiction_scopes),
            sensitive_clearance=self.sensitive_clearance,
            is_active=self.is_active,
            permissions=self.permissions,
        )

    def to_option(self) -> DevelopmentPersonaOption:
        return DevelopmentPersonaOption(
            persona_id=self.persona_id,
            display_name=self.display_name,
            role_label=self.role_label,
            roles=list(self.roles),
            department_id=self.department_id,
            department_name=self.department_name,
            workspace_ids=list(self.workspace_ids),
            allowed_domains=list(self.allowed_domains),
            jurisdiction_scopes=list(self.jurisdiction_scopes),
            sensitive_clearance=self.sensitive_clearance,
            summary=self.summary,
            permissions=self.permissions,
            is_active=self.is_active,
        )


DEV_PERSONAS: dict[str, PersonaDefinition] = {
    "DEV_DISTRICT_ADMIN": PersonaDefinition(
        persona_id="DEV_DISTRICT_ADMIN",
        actor_id="actor_dev_district_admin",
        display_name="A. Deshmukh (Demo District Admin)",
        role_label="District Administrator",
        roles=("ROLE_DISTRICT_ADMIN", "ROLE_SUPERVISOR"),
        department_id="DEPT-DISTRICT-COMMAND",
        department_name="District Grievance Command (DIST-01)",
        workspace_ids=("DISTRICT_OVERVIEW", "CYBERCRIME_WORKSPACE", "GENERAL_GRIEVANCES"),
        allowed_domains=("CYBERCRIME", "PROPERTY_THEFT"),
        allowed_categories=(
            "CYBER_FINANCIAL_FRAUD",
            "CYBER_IDENTITY_THEFT",
            "CYBER_SECURITY_ATTACKS",
            "CYBER_HARASSMENT_SOCIAL",
            "CYBER_OTHER",
            "PROPERTY_THEFT_OTHER",
            "UNCLASSIFIED",
        ),
        jurisdiction_scopes=("DIST-01",),
        sensitive_clearance=False,
        is_active=True,
        summary=(
            "Fictional District-01 command persona with cross-domain non-restricted queue "
            "visibility; restricted Women Safety, Child Protection, and CSAM remain masked."
        ),
        permissions=PermissionSummary(
            can_view_cases=True,
            can_update_status=True,
            can_assign_cases=True,
            can_escalate_cases=True,
            can_view_sensitive_fields=False,
            can_export_masked=True,
            can_edit_location=True,
            can_review_location_recurrence=True,
            can_review_duplicates=True,
            can_manage_sla=True,
            can_view_research_preview=True,
        ),
    ),
    "DEV_CYBER_ADMIN": PersonaDefinition(
        persona_id="DEV_CYBER_ADMIN",
        actor_id="actor_dev_cyber_admin",
        display_name="R. Kulkarni (Demo Cyber Supervisor)",
        role_label="Cybercrime Supervisor",
        roles=("ROLE_CYBER_SUPERVISOR", "ROLE_CYBER_OFFICER"),
        department_id="DEPT-CYBER-CELL",
        department_name="Cybercrime Investigation Cell (DIST-01)",
        workspace_ids=("CYBERCRIME_WORKSPACE",),
        allowed_domains=("CYBERCRIME",),
        allowed_categories=(
            "CYBER_FINANCIAL_FRAUD",
            "CYBER_IDENTITY_THEFT",
            "CYBER_SECURITY_ATTACKS",
            "CYBER_HARASSMENT_SOCIAL",
            "CYBER_OTHER",
        ),
        jurisdiction_scopes=("DIST-01",),
        sensitive_clearance=False,
        is_active=True,
        summary=(
            "Fictional Cybercrime Cell supervisor for District-01 covering all five frozen "
            "cybercrime categories without restricted cell or external district access."
        ),
        permissions=PermissionSummary(
            can_view_cases=True,
            can_update_status=True,
            can_assign_cases=True,
            can_escalate_cases=True,
            can_view_sensitive_fields=False,
            can_export_masked=False,
            can_edit_location=True,
            can_review_location_recurrence=True,
            can_review_duplicates=True,
            can_manage_sla=True,
            can_view_research_preview=True,
        ),
    ),
    "DEV_FIN_FRAUD_OFFICER": PersonaDefinition(
        persona_id="DEV_FIN_FRAUD_OFFICER",
        actor_id="actor_dev_fin_fraud_officer",
        display_name="M. Joshi (Demo Financial Fraud Officer)",
        role_label="Financial Fraud Investigator",
        roles=("ROLE_FINANCIAL_CELL", "ROLE_CYBER_OFFICER"),
        department_id="DEPT-CYBER-FIN-FRAUD",
        department_name="Online Financial Fraud Unit",
        workspace_ids=("CYBERCRIME_WORKSPACE",),
        allowed_domains=("CYBERCRIME",),
        allowed_categories=("CYBER_FINANCIAL_FRAUD",),
        jurisdiction_scopes=("DIST-01", "DIST-02"),
        sensitive_clearance=False,
        is_active=True,
        summary=(
            "Fictional specialized investigator scoped strictly to CYBER_FINANCIAL_FRAUD "
            "cases across DIST-01 and DIST-02."
        ),
        permissions=PermissionSummary(
            can_view_cases=True,
            can_update_status=True,
            can_assign_cases=False,
            can_escalate_cases=True,
            can_view_sensitive_fields=False,
            can_export_masked=False,
            can_edit_location=False,
            can_review_location_recurrence=True,
            can_review_duplicates=True,
            can_manage_sla=False,
        ),
    ),
    "DEV_WOMEN_SAFETY_OFFICER": PersonaDefinition(
        persona_id="DEV_WOMEN_SAFETY_OFFICER",
        actor_id="actor_dev_women_safety_officer",
        display_name="S. Nair (Demo Women Safety Officer)",
        role_label="Women Safety Officer",
        roles=("ROLE_WOMEN_SAFETY_OFFICER", "ROLE_WOMEN_SAFETY_LIAISON"),
        department_id="DEPT-WOMEN-SAFETY",
        department_name="Women Safety Special Cell",
        workspace_ids=("WOMEN_SAFETY",),
        allowed_domains=("WOMEN_SAFETY",),
        allowed_categories=("RESTRICTED_WOMEN_HARASSMENT_ONLINE",),
        jurisdiction_scopes=("DIST-01", "DIST-02"),
        sensitive_clearance=True,
        is_active=True,
        summary=(
            "Fictional restricted special-cell officer authorized exclusively for the "
            "WOMEN_SAFETY workspace with sensitive field clearance."
        ),
        permissions=PermissionSummary(
            can_view_cases=True,
            can_update_status=True,
            can_assign_cases=False,
            can_escalate_cases=True,
            can_view_sensitive_fields=True,
            can_export_masked=False,
            can_edit_location=True,
            can_review_location_recurrence=True,
            can_review_duplicates=True,
            can_manage_sla=True,
        ),
    ),
    "DEV_CHILD_PROTECTION_OFFICER": PersonaDefinition(
        persona_id="DEV_CHILD_PROTECTION_OFFICER",
        actor_id="actor_dev_child_protection_officer",
        display_name="K. Verma (Demo Child Safeguarding Officer)",
        role_label="Child Safeguarding Officer",
        roles=("ROLE_CHILD_SAFEGUARDING_OFFICER",),
        department_id="DEPT-CHILD-PROTECTION",
        department_name="Child Safeguarding Unit",
        workspace_ids=("CHILD_PROTECTION",),
        allowed_domains=("CHILD_PROTECTION",),
        allowed_categories=("RESTRICTED_CSAM",),
        jurisdiction_scopes=("DIST-01", "DIST-02"),
        sensitive_clearance=True,
        is_active=True,
        summary=(
            "Fictional restricted safeguarding officer authorized exclusively for "
            "CHILD_PROTECTION (RESTRICTED_CSAM) records."
        ),
        permissions=PermissionSummary(
            can_view_cases=True,
            can_update_status=True,
            can_assign_cases=False,
            can_escalate_cases=True,
            can_view_sensitive_fields=True,
            can_export_masked=False,
            can_edit_location=True,
            can_review_location_recurrence=True,
            can_review_duplicates=True,
            can_manage_sla=True,
        ),
    ),
    "DEV_GENERAL_ADMIN": PersonaDefinition(
        persona_id="DEV_GENERAL_ADMIN",
        actor_id="actor_dev_general_admin",
        display_name="P. Gokhale (Demo General Triage Admin)",
        role_label="Intake & Triage Administrator",
        roles=("ROLE_INTAKE_TRIAGE_OFFICER", "ROLE_TRIAGE_SPECIALIST"),
        department_id="DEPT-GENERAL-TRIAGE",
        department_name="General Intake & Triage Desk",
        workspace_ids=("GENERAL_GRIEVANCES",),
        allowed_domains=("PROPERTY_THEFT", "CYBERCRIME"),
        allowed_categories=("CYBER_OTHER", "PROPERTY_THEFT_OTHER", "UNCLASSIFIED"),
        jurisdiction_scopes=("DIST-01", "DIST-02"),
        sensitive_clearance=False,
        is_active=True,
        summary=(
            "Fictional triage desk administrator handling GENERAL_GRIEVANCES, "
            "PROPERTY_THEFT, and ambiguous/unclassified intake cases."
        ),
        permissions=PermissionSummary(
            can_view_cases=True,
            can_update_status=True,
            can_assign_cases=True,
            can_escalate_cases=True,
            can_view_sensitive_fields=False,
            can_export_masked=False,
            can_edit_location=True,
            can_review_location_recurrence=True,
            can_review_duplicates=True,
            can_manage_sla=True,
            can_view_research_preview=True,
        ),
    ),
    "DEV_SENSITIVE_REVIEWER": PersonaDefinition(
        persona_id="DEV_SENSITIVE_REVIEWER",
        actor_id="actor_dev_sensitive_reviewer",
        display_name="N. Iyer (Demo Sensitive Content Reviewer)",
        role_label="Sensitive Content Specialist",
        roles=("ROLE_SENSITIVE_CONTENT_SPECIALIST", "ROLE_SPECIAL_CELL_SUPERVISOR"),
        department_id="DEPT-SENSITIVE-REVIEW",
        department_name="Sensitive Content Review Cell",
        workspace_ids=("SENSITIVE_CONTENT_REVIEW",),
        allowed_domains=("WOMEN_SAFETY", "CYBERCRIME"),
        allowed_categories=(
            "RESTRICTED_ONLINE_SEXUAL_ABUSE",
            "RESTRICTED_SEXUALLY_OBSCENE",
            "RESTRICTED_SEXUALLY_EXPLICIT",
        ),
        jurisdiction_scopes=("DIST-01", "DIST-02"),
        sensitive_clearance=True,
        is_active=True,
        summary=(
            "Fictional specialist authorized exclusively for the SENSITIVE_CONTENT_REVIEW "
            "workspace requiring mandatory human review."
        ),
        permissions=PermissionSummary(
            can_view_cases=True,
            can_update_status=True,
            can_assign_cases=True,
            can_escalate_cases=True,
            can_view_sensitive_fields=True,
            can_export_masked=False,
            can_edit_location=True,
            can_review_location_recurrence=True,
            can_review_duplicates=True,
            can_manage_sla=True,
        ),
    ),
    "DEV_READONLY_AUDITOR": PersonaDefinition(
        persona_id="DEV_READONLY_AUDITOR",
        actor_id="actor_dev_readonly_auditor",
        display_name="V. Sharma (Demo Compliance Auditor)",
        role_label="Read-Only Compliance Auditor",
        roles=("ROLE_READONLY_AUDITOR",),
        department_id="DEPT-INTERNAL-AUDIT",
        department_name="Compliance & Audit Directorate",
        workspace_ids=("DISTRICT_OVERVIEW", "CYBERCRIME_WORKSPACE", "GENERAL_GRIEVANCES"),
        allowed_domains=("CYBERCRIME", "PROPERTY_THEFT"),
        allowed_categories=(
            "CYBER_FINANCIAL_FRAUD",
            "CYBER_IDENTITY_THEFT",
            "CYBER_SECURITY_ATTACKS",
            "CYBER_HARASSMENT_SOCIAL",
            "CYBER_OTHER",
            "PROPERTY_THEFT_OTHER",
            "UNCLASSIFIED",
        ),
        jurisdiction_scopes=("DIST-01", "DIST-02"),
        sensitive_clearance=False,
        is_active=True,
        summary=(
            "Fictional compliance auditor with strictly read-only inspection across "
            "non-restricted cases and zero mutation or restricted clearance."
        ),
        permissions=PermissionSummary(
            can_view_cases=True,
            can_update_status=False,
            can_assign_cases=False,
            can_escalate_cases=False,
            can_view_sensitive_fields=False,
            can_export_masked=True,
            can_edit_location=False,
            can_review_location_recurrence=False,
            can_review_duplicates=False,
        ),
    ),
    "DEV_INACTIVE_OFFICER": PersonaDefinition(
        persona_id="DEV_INACTIVE_OFFICER",
        actor_id="actor_dev_inactive",
        display_name="D. Rao (Inactive Demo Account)",
        role_label="Deactivated Officer",
        roles=("ROLE_CYBER_OFFICER",),
        department_id="DEPT-CYBER-CELL",
        department_name="Cybercrime Investigation Cell (DIST-01)",
        workspace_ids=("CYBERCRIME_WORKSPACE",),
        allowed_domains=("CYBERCRIME",),
        allowed_categories=("CYBER_FINANCIAL_FRAUD",),
        jurisdiction_scopes=("DIST-01",),
        sensitive_clearance=False,
        is_active=False,
        summary="Inactive test account used to verify deactivated persona rejection.",
        permissions=PermissionSummary(
            can_view_cases=False,
            can_update_status=False,
            can_assign_cases=False,
            can_escalate_cases=False,
            can_view_sensitive_fields=False,
            can_export_masked=False,
            can_edit_location=False,
            can_review_location_recurrence=False,
            can_review_duplicates=False,
        ),
    ),
}


def list_active_persona_definitions() -> list[PersonaDefinition]:
    """Return the 8 canonical active development personas in deterministic order."""
    return [persona for persona in DEV_PERSONAS.values() if persona.is_active]


def get_persona_definition(persona_id: str) -> PersonaDefinition | None:
    """Resolve a persona definition by exact persona_id."""
    return DEV_PERSONAS.get(persona_id)
