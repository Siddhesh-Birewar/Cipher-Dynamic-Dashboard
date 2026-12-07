"""Versioned multilingual template catalog loader and safe variable renderer (B08)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import cast

from app.core.errors import AppError
from app.schemas.communication import (
    CommunicationTemplateModel,
    CommunicationTemplateVariantModel,
    MessageKindLiteral,
)

PLACEHOLDER_RE = re.compile(r"\{\{([a-zA-Z0-9_]+)\}\}")
UNSAFE_TOKENS = ("{{", "}}", "{%", "%}", "<script", "</script", "__")


class CommunicationTemplateEngine:
    """Loads versioned templates and safely renders validated variables without injection."""

    def __init__(self, config_path: Path) -> None:
        self._config_path = config_path
        self._templates: list[CommunicationTemplateModel] = []
        self._by_id: dict[str, CommunicationTemplateModel] = {}
        self.provenance_notice = (
            "Demonstration multilingual templates only. "
            "Not verified official government notices."
        )
        self._load()

    def _load(self) -> None:
        if not self._config_path.exists():
            return
        raw = json.loads(self._config_path.read_text(encoding="utf-8"))
        self.provenance_notice = str(raw.get("provenance_notice", self.provenance_notice))
        loaded: list[CommunicationTemplateModel] = []
        by_id: dict[str, CommunicationTemplateModel] = {}
        for item in raw.get("templates", []):
            variants: dict[str, CommunicationTemplateVariantModel] = {}
            for lang, v in item.get("variants", {}).items():
                variants[str(lang)] = CommunicationTemplateVariantModel(
                    language=str(lang),
                    subject=str(v["subject"]),
                    body=str(v["body"]),
                )
            tpl = CommunicationTemplateModel(
                template_id=str(item["template_id"]),
                template_version=str(item["template_version"]),
                message_kind=cast(MessageKindLiteral, item["message_kind"]),
                label=str(item["label"]),
                provenance="DEMONSTRATION",
                is_verified_official_notice=bool(
                    raw.get("is_verified_official_notice", False)
                ),
                allowed_variables=[str(x) for x in item.get("allowed_variables", [])],
                variants=variants,
            )
            loaded.append(tpl)
            by_id[tpl.template_id] = tpl
        self._templates = loaded
        self._by_id = by_id

    def list_templates(self) -> list[CommunicationTemplateModel]:
        return list(self._templates)

    def get_template(self, template_id: str) -> CommunicationTemplateModel | None:
        return self._by_id.get(template_id)

    @staticmethod
    def validate_safe_text(value: str, field_name: str) -> None:
        lowered = value.lower()
        for tok in UNSAFE_TOKENS:
            if tok in lowered:
                raise AppError(
                    status_code=422,
                    code="INVALID_TEMPLATE_VARIABLES",
                    title="Unsafe Template Content Rejected",
                    message=(
                        f"Disallowed token '{tok}' detected in '{field_name}'. "
                        "Template injection syntax is rejected."
                    ),
                )

    def render(
        self,
        *,
        template_id: str,
        language: str,
        variables: dict[str, str],
    ) -> tuple[CommunicationTemplateModel, str, str]:
        tpl = self._by_id.get(template_id)
        if tpl is None:
            raise AppError(
                status_code=404,
                code="TEMPLATE_NOT_FOUND",
                title="Communication Template Not Found",
                message=f"Template '{template_id}' was not found.",
            )
        variant = tpl.variants.get(language) or tpl.variants.get("en")
        if variant is None:
            raise AppError(
                status_code=422,
                code="UNSUPPORTED_TEMPLATE_LANGUAGE",
                title="Unsupported Template Language",
                message=f"Language '{language}' is unavailable for '{template_id}'.",
            )
        allowed = set(tpl.allowed_variables)
        unknown = [k for k in variables if k not in allowed]
        if unknown:
            raise AppError(
                status_code=422,
                code="INVALID_TEMPLATE_VARIABLES",
                title="Invalid Template Variables",
                message=(
                    f"Unsupported variables {unknown} for template '{template_id}'. "
                    f"Allowed: {sorted(allowed)}."
                ),
            )
        missing = [k for k in tpl.allowed_variables if not str(variables.get(k, "")).strip()]
        if missing:
            raise AppError(
                status_code=422,
                code="MISSING_TEMPLATE_VARIABLES",
                title="Missing Required Template Variables",
                message=f"Missing required template variables: {missing}.",
            )
        for k, val in variables.items():
            self.validate_safe_text(str(val), f"template_variables.{k}")

        def _subst(template_text: str) -> str:
            return PLACEHOLDER_RE.sub(
                lambda m: str(variables[m.group(1)]).strip(),
                template_text,
            )

        return tpl, _subst(variant.subject), _subst(variant.body)
