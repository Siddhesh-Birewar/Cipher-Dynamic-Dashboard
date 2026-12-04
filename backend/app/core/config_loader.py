import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class FrozenConfigSummary(BaseModel):
    """Non-sensitive metadata summary of imported frozen CIPHER configurations."""

    taxonomy_version: str
    domain_count: int
    workspace_config_count: int
    widget_count: int
    feature_flags_version: str
    compatibility_notes: list[str] = Field(default_factory=list)


class FrozenConfigError(RuntimeError):
    """Raised when frozen configuration artifacts fail validation."""


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FrozenConfigError(f"Required frozen configuration file missing: {path.name}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FrozenConfigError(f"Invalid JSON in frozen configuration: {path.name}") from exc
    if not isinstance(data, dict):
        raise FrozenConfigError(f"Configuration root must be a JSON object: {path.name}")
    return data


def load_and_validate_frozen_configs(configs_dir: Path) -> FrozenConfigSummary:
    """Safely load and validate the 16 imported frozen JSON configurations."""
    base = configs_dir.resolve()
    taxonomy = _load_json(base / "taxonomy" / "v1" / "CIPHER_V1_TAXONOMY.json")
    flags = _load_json(base / "feature_flags" / "v1_feature_flags.json")
    engine_schemas = _load_json(base / "dashboards" / "schemas" / "engine_schemas.json")
    widget_registry = _load_json(base / "dashboards" / "widget_registry.json")
    form_schemas = _load_json(base / "dashboards" / "form_schemas.json")

    for req_key in ("taxonomy_version", "domains", "workspaces", "cybercrime_categories"):
        if req_key not in taxonomy:
            raise FrozenConfigError(f"Taxonomy missing required key: {req_key}")

    if "disabled_pending_validation" not in flags or "version" not in flags:
        raise FrozenConfigError("Feature flags config missing required keys.")

    if "definitions" not in engine_schemas:
        raise FrozenConfigError("Engine schemas missing definitions.")

    widgets = widget_registry.get("widgets", [])
    if not isinstance(widgets, list) or not widgets:
        raise FrozenConfigError("Widget registry must contain a non-empty widgets list.")
    valid_widget_ids = {
        w["widget_id"] for w in widgets if isinstance(w, dict) and "widget_id" in w
    }

    if "common_citizen_fields" not in form_schemas:
        raise FrozenConfigError("Form schemas missing common_citizen_fields.")

    workspaces_dir = base / "dashboards" / "workspaces"
    workspace_files = sorted(workspaces_dir.glob("*.json"))
    if not workspace_files:
        raise FrozenConfigError("No workspace dashboard configs found.")

    required_dashboard_keys = set(
        engine_schemas["definitions"]["DashboardDefinition"]["required"]
    )
    for ws_file in workspace_files:
        ws_cfg = _load_json(ws_file)
        missing = required_dashboard_keys - set(ws_cfg.keys())
        if missing:
            raise FrozenConfigError(
                f"Workspace config {ws_file.name} missing keys: {sorted(missing)}"
            )
        for wid in ws_cfg.get("widgets", []):
            if wid not in valid_widget_ids:
                raise FrozenConfigError(
                    f"Workspace config {ws_file.name} uses unknown widget {wid}"
                )

    return FrozenConfigSummary(
        taxonomy_version=str(taxonomy["taxonomy_version"]),
        domain_count=len(taxonomy.get("domains", [])),
        workspace_config_count=len(workspace_files),
        widget_count=len(widgets),
        feature_flags_version=str(flags["version"]),
        compatibility_notes=[
            (
                "D05 must extend DashboardDefinition (v1.1.0) for Individual Case "
                "Intelligence (M01-M22)."
            ),
            (
                "Imported V1 workspace configs reflect department/category queues and "
                "do not cover case-detail cards alone."
            ),
        ],
    )
