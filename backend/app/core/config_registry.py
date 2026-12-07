import hashlib
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

from app.core.conditions import evaluate_condition
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.config_engine import (
    AuthorizedDashboardSection,
    AuthorizedDynamicFieldDescriptor,
    AuthorizedWidgetDescriptor,
    AuthorizedWorkflowRepresentation,
    AuthorizedWorkflowStage,
    CaseDashboardConfigFile,
    CaseDashboardDefinitionResponse,
    ConfigurationProvenance,
    DynamicFieldDefinition,
    WidgetCatalogEntry,
    WorkspaceDashboardDefinitionResponse,
    WorkspaceFilterDescriptor,
    WorkspaceQueueColumnDescriptor,
)

VALID_PERMISSION_FLAGS = {
    "can_view_cases",
    "can_update_status",
    "can_assign_cases",
    "can_escalate_cases",
    "can_view_sensitive_fields",
    "can_export_masked",
    "can_edit_location",
    "can_review_location_recurrence",
}


class ConfigValidationError(RuntimeError):
    """Raised when configuration registries fail startup schema/reference validation."""


class BackendConfigRegistry:
    """Deterministic registry validating V1 workspace configs and V1.1 case definitions."""

    def __init__(self, configs_dir: Path) -> None:
        self.configs_dir = configs_dir.resolve()
        self.taxonomy_version: str = ""
        self.valid_domains: set[str] = set()
        self.valid_workspaces: dict[str, dict[str, Any]] = {}
        self.valid_categories: set[str] = set()
        self.widget_catalog: dict[str, WidgetCatalogEntry] = {}
        self.workspace_configs: dict[str, dict[str, Any]] = {}
        self.case_configs: dict[str, CaseDashboardConfigFile] = {}
        self.case_config_sources: dict[str, str] = {}
        self.case_config_hashes: dict[str, str] = {}
        self.fallback_config_id: str = "DEFAULT_GENERIC_CASE"
        self.load_and_validate()

    def _read_json(self, path: Path) -> tuple[dict[str, Any], str]:
        resolved = path.resolve()
        if not str(resolved).startswith(str(self.configs_dir)):
            raise ConfigValidationError(
                f"Configuration path escapes approved root: {path.name}"
            )
        if not resolved.is_file():
            raise ConfigValidationError(f"Missing required configuration file: {path.name}")
        raw_text = resolved.read_text(encoding="utf-8")
        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise ConfigValidationError(f"Malformed JSON in {path.name}") from exc
        if not isinstance(data, dict):
            raise ConfigValidationError(f"JSON root must be an object in {path.name}")
        digest = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()[:16]
        return data, digest

    def load_and_validate(self) -> None:
        tax, _ = self._read_json(
            self.configs_dir / "taxonomy" / "v1" / "CIPHER_V1_TAXONOMY.json"
        )
        self.taxonomy_version = str(tax["taxonomy_version"])
        self.valid_domains = {d["domain_id"] for d in tax.get("domains", [])}
        self.valid_workspaces = {w["workspace_id"]: w for w in tax.get("workspaces", [])}
        self.valid_categories = (
            {
                c["category_id"] if isinstance(c, dict) else str(c)
                for c in tax.get("cybercrime_categories", [])
            }
            | {
                c["category_id"] if isinstance(c, dict) else str(c)
                for c in tax.get("restricted_categories", [])
            }
            | {"PROPERTY_THEFT_OTHER", "UNCLASSIFIED"}
        )

        v1_widgets, _ = self._read_json(
            self.configs_dir / "dashboards" / "widget_registry.json"
        )
        v1_1_widgets, _ = self._read_json(
            self.configs_dir / "dashboards" / "widget_registry_v1_1.json"
        )
        for raw_widget in v1_widgets.get("widgets", []):
            impl_status = "IMPLEMENTED" if raw_widget.get("enabled") else "UNAVAILABLE"
            entry = WidgetCatalogEntry.model_validate(
                {**raw_widget, "implementation_status": impl_status}
            )
            if entry.widget_id in self.widget_catalog:
                raise ConfigValidationError(f"Duplicate widget_id: {entry.widget_id}")
            self.widget_catalog[entry.widget_id] = entry

        for raw_widget in v1_1_widgets.get("case_widgets", []):
            entry = WidgetCatalogEntry.model_validate(raw_widget)
            if entry.widget_id in self.widget_catalog:
                raise ConfigValidationError(f"Duplicate widget_id: {entry.widget_id}")
            self.widget_catalog[entry.widget_id] = entry

        # Load frozen V1 workspace configurations cleanly.
        for ws_file in sorted((self.configs_dir / "dashboards" / "workspaces").glob("*.json")):
            ws_data, _ = self._read_json(ws_file)
            ws_id = str(ws_data["workspace_id"])
            dash_id = str(ws_data["dashboard_id"])
            if ws_id not in self.valid_workspaces:
                raise ConfigValidationError(
                    f"Unknown workspace_id '{ws_id}' in {ws_file.name}"
                )
            self.workspace_configs[dash_id] = ws_data

        # Load & strictly validate V1.1 case configurations.
        cases_dir = self.configs_dir / "dashboards" / "cases"
        case_files = sorted(cases_dir.glob("*.json"))
        if not case_files:
            raise ConfigValidationError("No v1.1 case definitions found under cases/.")

        seen_field_errors: list[str] = []
        for case_file in case_files:
            raw_case, digest = self._read_json(case_file)
            cfg = CaseDashboardConfigFile.model_validate(raw_case)

            if cfg.config_id in self.case_configs:
                raise ConfigValidationError(
                    f"Duplicate config_id '{cfg.config_id}' in {case_file.name}"
                )
            if cfg.workspace_id not in self.valid_workspaces:
                raise ConfigValidationError(
                    f"Unknown workspace '{cfg.workspace_id}' in {cfg.config_id}"
                )
            if cfg.domain_id is not None and cfg.domain_id not in self.valid_domains:
                raise ConfigValidationError(
                    f"Unknown domain_id '{cfg.domain_id}' in {cfg.config_id}"
                )
            for cat in cfg.category_ids:
                if cat not in self.valid_categories:
                    raise ConfigValidationError(
                        f"Unknown category_id '{cat}' in {cfg.config_id}"
                    )
            for widget_id in cfg.widgets:
                if widget_id not in self.widget_catalog:
                    raise ConfigValidationError(
                        f"Unknown widget reference '{widget_id}' in {cfg.config_id}"
                    )

            seen_sections: set[str] = set()
            seen_fields: set[str] = set()
            for section in cfg.sections:
                if section.section_id in seen_sections:
                    seen_field_errors.append(
                        f"Duplicate section_id '{section.section_id}' in {cfg.config_id}"
                    )
                seen_sections.add(section.section_id)
                for field in section.fields:
                    if field.field_id in seen_fields:
                        seen_field_errors.append(
                            f"Duplicate field_id '{field.field_id}' in {cfg.config_id}"
                        )
                    seen_fields.add(field.field_id)
                    for perm in field.required_permissions:
                        if perm not in VALID_PERMISSION_FLAGS:
                            seen_field_errors.append(
                                f"Unsupported permission '{perm}' on {field.field_id}"
                            )

            seen_stages: set[str] = set()
            for stage in cfg.workflow.stages:
                if stage.stage_id in seen_stages:
                    seen_field_errors.append(
                        f"Duplicate workflow stage '{stage.stage_id}' in {cfg.config_id}"
                    )
                seen_stages.add(stage.stage_id)

            if seen_field_errors:
                raise ConfigValidationError("; ".join(seen_field_errors))

            self.case_configs[cfg.config_id] = cfg
            self.case_config_sources[cfg.config_id] = case_file.name
            self.case_config_hashes[cfg.config_id] = digest

        if self.fallback_config_id not in self.case_configs:
            raise ConfigValidationError(
                "Required DEFAULT_GENERIC_CASE fallback config missing."
            )

    @staticmethod
    def actor_has_permission(actor: AdministratorIdentity, permission_flag: str) -> bool:
        return bool(getattr(actor.permissions, permission_flag, False))

    def actor_satisfies(
        self, actor: AdministratorIdentity, required_permissions: list[str]
    ) -> bool:
        return all(self.actor_has_permission(actor, flag) for flag in required_permissions)

    def resolve_case_config(
        self,
        *,
        explicit_config_id: str | None,
        domain_id: str,
        category_id: str,
        workspace_id: str,
        is_restricted: bool,
    ) -> tuple[CaseDashboardConfigFile, ConfigurationProvenance, str | None]:
        """Deterministic resolution precedence:
        1. Explicit compatible case config
        2. Domain + category/subdomain match
        3. Domain-level default (never crosses restricted/non-restricted boundary)
        4. Authorized generic fallback DEFAULT_GENERIC_CASE
        """
        fallback_reason: str | None = None

        if explicit_config_id and explicit_config_id in self.case_configs:
            candidate = self.case_configs[explicit_config_id]
            compatible_domain = candidate.domain_id in {None, domain_id}
            compatible_restriction = candidate.is_restricted == is_restricted
            if compatible_domain and compatible_restriction:
                return (
                    candidate,
                    ConfigurationProvenance(
                        resolution_strategy="EXPLICIT_CASE_CONFIG",
                        source_filename=self.case_config_sources[candidate.config_id],
                        registry_version="1.1.0",
                        taxonomy_version=self.taxonomy_version,
                    ),
                    None,
                )

        # Ambiguous or unclassified intake always resolves safely to generic fallback.
        if category_id in {"UNCLASSIFIED", "UNKNOWN"}:
            fallback = self.case_configs[self.fallback_config_id]
            return (
                fallback,
                ConfigurationProvenance(
                    resolution_strategy="GENERIC_FALLBACK",
                    source_filename=self.case_config_sources[fallback.config_id],
                    registry_version="1.1.0",
                    taxonomy_version=self.taxonomy_version,
                ),
                (
                    f"Classification '{category_id}' is ambiguous or unclassified; "
                    "using safe generic fallback configuration."
                ),
            )

        # Precedence 2: Domain + Category match (workspace-matched for restricted cells).
        for cfg in self.case_configs.values():
            if cfg.is_fallback:
                continue
            if (
                cfg.domain_id == domain_id
                and category_id in cfg.category_ids
                and cfg.is_restricted == is_restricted
                and (not is_restricted or cfg.workspace_id == workspace_id)
            ):
                return (
                    cfg,
                    ConfigurationProvenance(
                        resolution_strategy="DOMAIN_AND_CATEGORY",
                        source_filename=self.case_config_sources[cfg.config_id],
                        registry_version="1.1.0",
                        taxonomy_version=self.taxonomy_version,
                    ),
                    None,
                )

        # Precedence 3: Domain default (same workspace scope).
        for cfg in self.case_configs.values():
            if (
                not cfg.is_fallback
                and cfg.is_domain_default
                and cfg.domain_id == domain_id
                and cfg.is_restricted == is_restricted
                and cfg.workspace_id == workspace_id
            ):
                fallback_reason = (
                    f"No exact category definition for '{category_id}'; resolved "
                    f"domain default '{cfg.config_id}'."
                )
                return (
                    cfg,
                    ConfigurationProvenance(
                        resolution_strategy="DOMAIN_DEFAULT",
                        source_filename=self.case_config_sources[cfg.config_id],
                        registry_version="1.1.0",
                        taxonomy_version=self.taxonomy_version,
                    ),
                    fallback_reason,
                )

        # Precedence 4: Generic authorized fallback (never grants restricted access).
        fallback = self.case_configs[self.fallback_config_id]
        fallback_reason = (
            f"Classification '{category_id}' is unclassified or unsupported; "
            "using safe generic fallback configuration."
        )
        return (
            fallback,
            ConfigurationProvenance(
                resolution_strategy="GENERIC_FALLBACK",
                source_filename=self.case_config_sources[fallback.config_id],
                registry_version="1.1.0",
                taxonomy_version=self.taxonomy_version,
            ),
            fallback_reason,
        )

    def filter_case_field_values(
        self,
        *,
        config: CaseDashboardConfigFile,
        actor: AdministratorIdentity,
        raw_values: dict[str, Any],
    ) -> dict[str, Any]:
        """Return only safe/authorized dynamic field values, masking unpermitted PII fields."""
        field_index: dict[str, DynamicFieldDefinition] = {
            f.field_id: f for s in config.sections for f in s.fields
        }
        filtered: dict[str, Any] = {}
        for field_id, field_def in field_index.items():
            val = raw_values.get(field_id)
            is_sensitive = (
                field_def.pii_sensitive or field_def.sensitivity_level == "RESTRICTED"
            )
            lacks_clearance = is_sensitive and not actor.permissions.can_view_sensitive_fields
            lacks_perm = not self.actor_satisfies(actor, field_def.required_permissions)
            if lacks_clearance or lacks_perm:
                filtered[field_id] = "[REDACTED]" if val is not None else None
            else:
                filtered[field_id] = val
        return filtered

    def build_authorized_case_definition(
        self,
        *,
        grievance_id: str,
        explicit_config_id: str | None,
        domain_id: str,
        category_id: str,
        workspace_id: str,
        is_restricted: bool,
        workflow_stage_id: str,
        case_context: dict[str, Any],
        actor: AdministratorIdentity,
    ) -> CaseDashboardDefinitionResponse:
        config, provenance, fallback_reason = self.resolve_case_config(
            explicit_config_id=explicit_config_id,
            domain_id=domain_id,
            category_id=category_id,
            workspace_id=workspace_id,
            is_restricted=is_restricted,
        )

        eval_ctx = {
            "case": case_context,
            "dynamic_fields": case_context.get("dynamic_fields", {}),
            "actor": {
                "persona_id": actor.persona_id,
                "sensitive_clearance": actor.sensitive_clearance,
                "permissions": actor.permissions.model_dump(),
            },
        }

        can_mutate = (
            actor.permissions.can_update_status
            and "ROLE_READONLY_AUDITOR" not in actor.roles
            and (not is_restricted or actor.sensitive_clearance)
        )
        effective_restrictions = list(config.sensitivity_restrictions)
        if is_restricted:
            for safeguard in ("RESTRICTED_ACCESS", "NO_PUBLIC_EXPORT"):
                if safeguard not in effective_restrictions:
                    effective_restrictions.append(safeguard)

        authorized_sections: list[AuthorizedDashboardSection] = []
        for section in config.sections:
            section_visible = evaluate_condition(section.visibility_condition, eval_ctx)
            descriptors: list[AuthorizedDynamicFieldDescriptor] = []
            for field in section.fields:
                is_sensitive = field.pii_sensitive or field.sensitivity_level == "RESTRICTED"
                masked = is_sensitive and not actor.permissions.can_view_sensitive_fields
                has_perm = self.actor_satisfies(actor, field.required_permissions)
                field_visible = (
                    section_visible
                    and has_perm
                    and evaluate_condition(field.visibility_condition, eval_ctx)
                )
                edit_cond_ok = evaluate_condition(field.editability_condition, eval_ctx)
                editable_now = (
                    can_mutate and field.editable and has_perm and not masked and edit_cond_ok
                )
                descriptors.append(
                    AuthorizedDynamicFieldDescriptor(
                        field_id=field.field_id,
                        label=field.label,
                        description=field.description,
                        field_type=field.field_type,
                        required=field.required,
                        editable_for_current_user=editable_now,
                        is_verified_only=field.is_verified_only,
                        pii_sensitive=field.pii_sensitive,
                        sensitivity_level=field.sensitivity_level,
                        allowed_values=list(field.allowed_values),
                        display_format=field.display_format,
                        validation=field.validation,
                        visibility_condition=field.visibility_condition,
                        currently_visible=field_visible,
                        is_masked_for_current_user=masked,
                    )
                )
            authorized_sections.append(
                AuthorizedDashboardSection(
                    section_id=section.section_id,
                    title=section.title,
                    description=section.description,
                    currently_visible=section_visible,
                    fields=descriptors,
                )
            )

        authorized_widgets: list[AuthorizedWidgetDescriptor] = []
        for wid in config.widgets:
            catalog_entry = self.widget_catalog[wid]
            permitted = self.actor_satisfies(actor, catalog_entry.required_permissions)
            status = catalog_entry.implementation_status if permitted else "UNAUTHORIZED"
            authorized_widgets.append(
                AuthorizedWidgetDescriptor(
                    widget_id=catalog_entry.widget_id,
                    title=catalog_entry.title,
                    widget_type=catalog_entry.widget_type,
                    status=status,
                    data_source_tier=catalog_entry.data_source_tier,
                    enabled=catalog_entry.enabled and permitted,
                    empty_state_message=(
                        "Access restricted by server permission policy."
                        if not permitted
                        else catalog_entry.empty_state_message
                    ),
                )
            )

        sorted_stages = sorted(config.workflow.stages, key=lambda s: s.sequence)
        current_seq = next(
            (s.sequence for s in sorted_stages if s.stage_id == workflow_stage_id),
            sorted_stages[0].sequence,
        )
        active_stage_id = next(
            (s.stage_id for s in sorted_stages if s.stage_id == workflow_stage_id),
            sorted_stages[0].stage_id,
        )
        stages_out: list[AuthorizedWorkflowStage] = []
        for stage in sorted_stages:
            completion = (
                "COMPLETED"
                if stage.sequence < current_seq
                else "ACTIVE"
                if stage.stage_id == active_stage_id
                else "PENDING"
            )
            stages_out.append(
                AuthorizedWorkflowStage(
                    stage_id=stage.stage_id,
                    label=stage.label,
                    sequence=stage.sequence,
                    required_tasks=list(stage.required_tasks),
                    applicable=evaluate_condition(stage.applicable_condition, eval_ctx),
                    completion_state=completion,
                    permitted_for_current_user=self.actor_satisfies(
                        actor, stage.required_permissions
                    ),
                )
            )

        allowed_actions = [
            action for action in config.allowed_actions if (can_mutate or action == "VIEW")
        ]

        return CaseDashboardDefinitionResponse(
            grievance_id=grievance_id,
            config_id=config.config_id,
            schema_version=config.schema_version,
            display_name=config.display_name,
            domain_id=domain_id,
            category_id=category_id,
            workspace_id=workspace_id,
            is_fallback=config.is_fallback or fallback_reason is not None,
            fallback_reason=fallback_reason,
            provenance=provenance,
            sensitivity_restrictions=effective_restrictions,
            sections=authorized_sections,
            widgets=authorized_widgets,
            workflow=AuthorizedWorkflowRepresentation(
                workflow_id=config.workflow.workflow_id,
                display_name=config.workflow.display_name,
                is_demo_workflow=config.workflow.is_demo_workflow,
                current_stage_id=active_stage_id,
                stages=stages_out,
            ),
            allowed_actions=allowed_actions,
            feature_availability=dict(config.feature_availability),
        )

    def validate_and_extract_editable_fields(
        self,
        *,
        config: CaseDashboardConfigFile,
        actor: AdministratorIdentity,
        submitted_values: dict[str, Any],
        current_values: dict[str, Any],
    ) -> dict[str, Any]:
        """Reject protected keys, unknown keys, unpermitted fields, and invalid types."""
        protected_keys = {
            "grievance_id",
            "status",
            "owner",
            "assigned_officer_id",
            "department_id",
            "clearance",
            "is_restricted",
            "version",
        }
        field_index: dict[str, DynamicFieldDefinition] = {
            f.field_id: f for s in config.sections for f in s.fields
        }
        validated_updates: dict[str, Any] = {}

        for key, raw_val in submitted_values.items():
            if key in protected_keys or key not in field_index:
                raise AppError(
                    status_code=400,
                    code="UNPERMITTED_FIELD_MUTATION",
                    title="Unpermitted Dynamic Field Mutation",
                    message=(
                        f"Field '{key}' is protected or undefined in schema "
                        f"'{config.config_id}'."
                    ),
                )
            field_def = field_index[key]
            if not field_def.editable or field_def.field_type == "readonly":
                raise AppError(
                    status_code=403,
                    code="READONLY_FIELD_MUTATION",
                    title="Read-Only Field",
                    message=f"Field '{key}' cannot be modified.",
                )
            if not self.actor_satisfies(actor, field_def.required_permissions):
                raise AppError(
                    status_code=403,
                    code="FORBIDDEN_FIELD_MUTATION",
                    title="Insufficient Field Permission",
                    message=f"Your role lacks permission to edit '{key}'.",
                )
            if (
                field_def.pii_sensitive or field_def.sensitivity_level == "RESTRICTED"
            ) and not actor.permissions.can_view_sensitive_fields:
                raise AppError(
                    status_code=403,
                    code="FORBIDDEN_FIELD_MUTATION",
                    title="Sensitive Clearance Required",
                    message=f"Sensitive clearance is required to edit '{key}'.",
                )
            validated_updates[key] = _validate_typed_field_value(field_def, raw_val)

        merged = dict(current_values)
        merged.update(validated_updates)
        return merged

    def resolve_authorized_workspace_definition(
        self,
        *,
        actor: AdministratorIdentity,
        requested_workspace_id: str | None = None,
    ) -> WorkspaceDashboardDefinitionResponse:
        target_ws = requested_workspace_id or (
            actor.workspace_ids[0] if actor.workspace_ids else "GENERAL_GRIEVANCES"
        )
        if target_ws not in self.valid_workspaces:
            raise AppError(
                status_code=404,
                code="WORKSPACE_NOT_FOUND",
                title="Workspace Not Found",
                message=f"Workspace '{target_ws}' is not defined.",
            )
        if target_ws not in actor.workspace_ids:
            raise AppError(
                status_code=403,
                code="FORBIDDEN_WORKSPACE_ACCESS",
                title="Workspace Access Denied",
                message="You are not authorized for the requested workspace definition.",
            )

        ws_meta = self.valid_workspaces[target_ws]
        # Prefer primary overview config matching workspace_id from frozen V1 workspaces.
        matching_cfgs = [
            cfg for cfg in self.workspace_configs.values() if cfg["workspace_id"] == target_ws
        ]
        chosen = sorted(matching_cfgs, key=lambda item: str(item["dashboard_id"]))[0]

        widgets: list[AuthorizedWidgetDescriptor] = []
        for wid in chosen.get("widgets", []):
            entry = self.widget_catalog[wid]
            permitted = self.actor_satisfies(actor, entry.required_permissions)
            widgets.append(
                AuthorizedWidgetDescriptor(
                    widget_id=entry.widget_id,
                    title=entry.title,
                    widget_type=entry.widget_type,
                    status=entry.implementation_status if permitted else "UNAUTHORIZED",
                    data_source_tier=entry.data_source_tier,
                    enabled=entry.enabled and permitted,
                    empty_state_message=entry.empty_state_message,
                )
            )

        queue_columns = [
            WorkspaceQueueColumnDescriptor(key="case", label="Case Ref", visible=True),
            WorkspaceQueueColumnDescriptor(
                key="subject", label="Subject & Domain", visible=True
            ),
            WorkspaceQueueColumnDescriptor(
                key="priority", label="Priority & Status", visible=True
            ),
            WorkspaceQueueColumnDescriptor(key="sla", label="SLA", visible=True),
            WorkspaceQueueColumnDescriptor(key="assignment", label="Assignment", visible=True),
            WorkspaceQueueColumnDescriptor(key="action", label="Inspect", visible=True),
        ]

        allowed_domain_opts = ["ALL", *actor.allowed_domains]
        available_filters = [
            WorkspaceFilterDescriptor(
                filter_id="search", label="Search", filter_type="search", options=[]
            ),
            WorkspaceFilterDescriptor(
                filter_id="domain",
                label="Domain",
                filter_type="select",
                options=allowed_domain_opts,
            ),
            WorkspaceFilterDescriptor(
                filter_id="status",
                label="Status",
                filter_type="select",
                options=[
                    "ALL",
                    "SUBMITTED",
                    "TRIAGE",
                    "IN_REVIEW",
                    "CLARIFICATION_REQUESTED",
                    "ASSIGNED",
                    "ESCALATED",
                    "RESOLVED",
                    "REOPENED",
                    "CLOSED",
                ],
            ),
        ]

        can_mutate = (
            actor.permissions.can_update_status and "ROLE_READONLY_AUDITOR" not in actor.roles
        )
        allowed_actions = ["VIEW_QUEUE"]
        if can_mutate:
            allowed_actions.append("OPEN_AND_MUTATE_CASES")

        return WorkspaceDashboardDefinitionResponse(
            dashboard_id=str(chosen["dashboard_id"]),
            workspace_id=target_ws,
            display_name=str(chosen["display_name"]),
            is_restricted=bool(ws_meta.get("restricted", False)),
            sensitivity_restrictions=[
                str(x) for x in chosen.get("sensitivity_restrictions", [])
            ],
            queue_columns=queue_columns,
            available_filters=available_filters,
            overview_widgets=widgets,
            allowed_actions=allowed_actions,
            feature_availability={
                str(k): bool(v)
                for k, v in dict(chosen.get("feature_availability", {})).items()
            },
        )


def _validate_typed_field_value(field: DynamicFieldDefinition, value: Any) -> Any:
    if value is None or value == "":
        if field.required:
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Required Field Missing",
                message=f"Field '{field.label}' is required.",
            )
        return None

    v = field.validation
    ftype = field.field_type

    if ftype in {"text", "multiline_text", "reference_id"}:
        if not isinstance(value, str):
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Invalid Field Type",
                message=f"Field '{field.label}' must be text.",
            )
        cleaned = value.strip()
        if v and v.min_length is not None and len(cleaned) < v.min_length:
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Value Too Short",
                message=f"Field '{field.label}' must be at least {v.min_length} characters.",
            )
        if v and v.max_length is not None and len(cleaned) > v.max_length:
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Value Too Long",
                message=f"Field '{field.label}' must be at most {v.max_length} characters.",
            )
        if v and v.pattern and not re.match(v.pattern, cleaned):
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Pattern Mismatch",
                message=f"Field '{field.label}' does not match required format.",
            )
        return cleaned

    if ftype == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Invalid Integer",
                message=f"Field '{field.label}' must be a whole number.",
            )
        _check_numeric_bounds(field, float(value))
        return value

    if ftype in {"decimal", "currency"}:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Invalid Number",
                message=f"Field '{field.label}' must be numeric.",
            )
        num = round(float(value), 2)
        _check_numeric_bounds(field, num)
        return num

    if ftype == "boolean":
        if not isinstance(value, bool):
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Invalid Boolean",
                message=f"Field '{field.label}' must be true or false.",
            )
        return value

    if ftype == "enum":
        if not isinstance(value, str) or value not in field.allowed_values:
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Invalid Option",
                message=f"Field '{field.label}' must be one of {field.allowed_values}.",
            )
        return value

    if ftype == "multi_select":
        if not isinstance(value, list) or not all(
            isinstance(item, str) and item in field.allowed_values for item in value
        ):
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Invalid Multi-Select Options",
                message=(
                    f"Field '{field.label}' selections must be from {field.allowed_values}."
                ),
            )
        return value

    if ftype == "date":
        if not isinstance(value, str):
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Invalid Date",
                message=f"Field '{field.label}' must be an ISO date string (YYYY-MM-DD).",
            )
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Invalid Date Format",
                message=f"Field '{field.label}' must match YYYY-MM-DD.",
            ) from exc
        return value

    if ftype == "datetime":
        if not isinstance(value, str):
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Invalid Datetime",
                message=f"Field '{field.label}' must be an ISO-8601 timestamp.",
            )
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise AppError(
                status_code=400,
                code="FIELD_VALIDATION_FAILED",
                title="Invalid Datetime Format",
                message=f"Field '{field.label}' must be a valid ISO-8601 timestamp.",
            ) from exc
        return value

    return value


def _check_numeric_bounds(field: DynamicFieldDefinition, num: float) -> None:
    v = field.validation
    if v and v.min_value is not None and num < v.min_value:
        raise AppError(
            status_code=400,
            code="FIELD_VALIDATION_FAILED",
            title="Value Below Minimum",
            message=f"Field '{field.label}' must be >= {v.min_value}.",
        )
    if v and v.max_value is not None and num > v.max_value:
        raise AppError(
            status_code=400,
            code="FIELD_VALIDATION_FAILED",
            title="Value Above Maximum",
            message=f"Field '{field.label}' must be <= {v.max_value}.",
        )
