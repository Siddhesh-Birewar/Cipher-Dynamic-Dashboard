import json
from pathlib import Path
from typing import Literal

from ml.resolution_prediction.benchmarks import VersionedBenchmarkRegistry
from pydantic import BaseModel, ConfigDict

CanonicalDomainLiteral = Literal[
    "CYBERCRIME",
    "PROPERTY_THEFT",
    "WOMEN_SAFETY",
    "CHILD_PROTECTION",
    "GENERAL_GRIEVANCES",
]
CanonicalWorkspaceLiteral = Literal[
    "CYBERCRIME_WORKSPACE",
    "GENERAL_GRIEVANCES",
    "WOMEN_SAFETY",
    "CHILD_PROTECTION",
    "SENSITIVE_CONTENT_REVIEW",
]
PriorResolutionBasisLiteral = Literal[
    "EXACT_CITY",
    "EXACT_STATE",
    "TIER_AGGREGATE_FALLBACK",
    "MISSING",
]


class TaxonomyMappingError(ValueError):
    """Raised on unsupported, inconsistent, or ambiguous taxonomy/workspace mappings."""


class AmbiguousGeographyError(ValueError):
    """Raised when a bare city/locality requires explicit state disambiguation."""


class MissingGeographyError(ValueError):
    """Raised when a location cannot be resolved without silent fallback."""


# Ambiguous Indian cities that exist across multiple States/UTs and require state_hint.
AMBIGUOUS_INDIAN_CITIES: dict[str, tuple[str, ...]] = {
    "aurangabad": ("Maharashtra", "Bihar"),
    "bilaspur": ("Chhattisgarh", "Himachal Pradesh"),
    "hamirpur": ("Himachal Pradesh", "Uttar Pradesh"),
    "pratapgarh": ("Rajasthan", "Uttar Pradesh"),
    "raipur": ("Chhattisgarh", "Uttarakhand"),
}

# Canonical NCRB city-to-(city_state_key, state) aliases so 'Mumbai' hits Mumbai, not 60% mean.
CANONICAL_CITY_ALIASES: dict[str, tuple[str, str]] = {
    "ahmedabad": ("Ahmedabad (Gujarat)", "Gujarat"),
    "bengaluru": ("Bengaluru (Karnataka)", "Karnataka"),
    "bangalore": ("Bengaluru (Karnataka)", "Karnataka"),
    "chennai": ("Chennai (Tamil Nadu)", "Tamil Nadu"),
    "coimbatore": ("Coimbatore (Tamil Nadu)", "Tamil Nadu"),
    "delhi": ("Delhi City", "Delhi"),
    "delhi city": ("Delhi City", "Delhi"),
    "new delhi": ("Delhi City", "Delhi"),
    "ghaziabad": ("Ghaziabad (Uttar Pradesh)", "Uttar Pradesh"),
    "hyderabad": ("Hyderabad (Telangana)", "Telangana"),
    "indore": ("Indore (Madhya Pradesh)", "Madhya Pradesh"),
    "jaipur": ("Jaipur (Rajasthan)", "Rajasthan"),
    "kanpur": ("Kanpur (Uttar Pradesh)", "Uttar Pradesh"),
    "kochi": ("Kochi (Kerala)", "Kerala"),
    "kolkata": ("Kolkata (West Bengal)", "West Bengal"),
    "kozhikode": ("Kozhikode (Kerala)", "Kerala"),
    "lucknow": ("Lucknow (Uttar Pradesh)", "Uttar Pradesh"),
    "mumbai": ("Mumbai (Maharashtra)", "Maharashtra"),
    "nagpur": ("Nagpur (Maharashtra)", "Maharashtra"),
    "patna": ("Patna (Bihar)", "Bihar"),
    "pune": ("Pune (Maharashtra)", "Maharashtra"),
    "surat": ("Surat (Gujarat)", "Gujarat"),
}

_LEGACY_DOMAIN_ALIASES: dict[str, CanonicalDomainLiteral] = {
    "CYBERCRIME": "CYBERCRIME",
    "PROPERTY_CRIME": "PROPERTY_THEFT",
    "PROPERTY_THEFT": "PROPERTY_THEFT",
    "WOMEN_SAFETY": "WOMEN_SAFETY",
    "CHILD_PROTECTION": "CHILD_PROTECTION",
    "SENIOR_CITIZENS": "GENERAL_GRIEVANCES",
    "GENERAL_GRIEVANCES": "GENERAL_GRIEVANCES",
}

_LEGACY_WORKSPACE_ALIASES: dict[str, CanonicalWorkspaceLiteral] = {
    "CYBERCRIME_CORE": "CYBERCRIME_WORKSPACE",
    "CYBERCRIME_WORKSPACE": "CYBERCRIME_WORKSPACE",
    "GENERAL_GRIEVANCES": "GENERAL_GRIEVANCES",
    "WOMEN_SAFETY": "WOMEN_SAFETY",
    "CHILD_PROTECTION": "CHILD_PROTECTION",
    "SENSITIVE_CONTENT_REVIEW": "SENSITIVE_CONTENT_REVIEW",
    "RESTRICTED_SEXUAL_CONTENT": "SENSITIVE_CONTENT_REVIEW",
}

_ALLOWED_WORKSPACES_BY_DOMAIN: dict[CanonicalDomainLiteral, set[CanonicalWorkspaceLiteral]] = {
    "CYBERCRIME": {"CYBERCRIME_WORKSPACE"},
    "PROPERTY_THEFT": {"GENERAL_GRIEVANCES"},
    "GENERAL_GRIEVANCES": {"GENERAL_GRIEVANCES"},
    "WOMEN_SAFETY": {"WOMEN_SAFETY", "SENSITIVE_CONTENT_REVIEW"},
    "CHILD_PROTECTION": {"CHILD_PROTECTION"},
}


class ResolvedCanonicalTaxonomy(BaseModel):
    """Validated mapping against frozen platform taxonomy v1.0.0 without mutating it."""

    model_config = ConfigDict(extra="forbid")

    domain_id: CanonicalDomainLiteral
    workspace_id: CanonicalWorkspaceLiteral
    category_id: str
    sub_cohort_tag: str | None = None
    is_restricted: bool
    empirical_prediction_ready: bool = False
    category_prediction_readiness_note: str
    taxonomy_version: str


class ResolvedLocationPriors(BaseModel):
    """Explicit location normalization and separated prior lookup result."""

    model_config = ConfigDict(extra="forbid")

    normalized_location_key: str
    resolved_state: str | None
    jurisdiction_tier: Literal["STATE_UT", "METRO_CITY"]
    police_pendency_prior_pct: float | None
    court_pendency_prior_pct: float | None
    recovery_rate_prior_pct: float | None
    prior_resolution_basis: PriorResolutionBasisLiteral
    explicit_missingness_note: str | None = None


def load_frozen_taxonomy(taxonomy_path: Path | None = None) -> dict:
    """Read frozen CIPHER_V1_TAXONOMY.json without altering it."""
    if taxonomy_path is None:
        taxonomy_path = (
            Path(__file__).resolve().parents[2]
            / "shared"
            / "configs"
            / "taxonomy"
            / "v1"
            / "CIPHER_V1_TAXONOMY.json"
        )
    return json.loads(taxonomy_path.read_text(encoding="utf-8"))


def map_canonical_taxonomy(
    *,
    raw_domain_id: str,
    category_id: str,
    raw_workspace_id: str | None = None,
    sub_cohort_tag: str | None = None,
    frozen_taxonomy: dict | None = None,
) -> ResolvedCanonicalTaxonomy:
    """Map V1/platform labels strictly against frozen taxonomy; reject invalid combinations."""
    tax = frozen_taxonomy or load_frozen_taxonomy()
    dom_norm = raw_domain_id.strip().upper()
    if dom_norm not in _LEGACY_DOMAIN_ALIASES:
        raise TaxonomyMappingError(f"Unsupported domain_id '{raw_domain_id}'.")
    canonical_domain = _LEGACY_DOMAIN_ALIASES[dom_norm]

    inferred_sub = sub_cohort_tag
    if dom_norm == "SENIOR_CITIZENS":
        inferred_sub = inferred_sub or "SENIOR_CITIZENS"

    if raw_workspace_id is None:
        default_ws_map: dict[CanonicalDomainLiteral, CanonicalWorkspaceLiteral] = {
            "CYBERCRIME": "CYBERCRIME_WORKSPACE",
            "PROPERTY_THEFT": "GENERAL_GRIEVANCES",
            "GENERAL_GRIEVANCES": "GENERAL_GRIEVANCES",
            "WOMEN_SAFETY": "WOMEN_SAFETY",
            "CHILD_PROTECTION": "CHILD_PROTECTION",
        }
        canonical_ws = default_ws_map[canonical_domain]
    else:
        ws_norm = raw_workspace_id.strip().upper()
        if ws_norm not in _LEGACY_WORKSPACE_ALIASES:
            raise TaxonomyMappingError(f"Unsupported workspace_id '{raw_workspace_id}'.")
        canonical_ws = _LEGACY_WORKSPACE_ALIASES[ws_norm]

    if canonical_ws not in _ALLOWED_WORKSPACES_BY_DOMAIN[canonical_domain]:
        raise TaxonomyMappingError(
            f"Incompatible workspace '{canonical_ws}' for domain '{canonical_domain}'."
        )

    cyber_cats = {c["category_id"]: c for c in tax.get("cybercrime_categories", [])}
    restricted_cats = {c["category_id"]: c for c in tax.get("restricted_categories", [])}
    cat_norm = category_id.strip().upper()

    if canonical_domain == "CYBERCRIME":
        if cat_norm in cyber_cats:
            meta = cyber_cats[cat_norm]
            note = (
                f"Category '{cat_norm}' readiness='{meta['classification_readiness']}'; "
                "lifecycle timing prediction unvalidated pending T11."
            )
            return ResolvedCanonicalTaxonomy(
                domain_id=canonical_domain,
                workspace_id=canonical_ws,
                category_id=cat_norm,
                sub_cohort_tag=inferred_sub,
                is_restricted=False,
                empirical_prediction_ready=False,
                category_prediction_readiness_note=note,
                taxonomy_version=tax["taxonomy_version"],
            )
        if cat_norm in restricted_cats:
            raise TaxonomyMappingError(
                f"Restricted category '{cat_norm}' cannot route under '{canonical_domain}'."
            )
        raise TaxonomyMappingError(f"Unknown cybercrime category '{category_id}'.")

    if canonical_domain in {"WOMEN_SAFETY", "CHILD_PROTECTION"}:
        if cat_norm not in restricted_cats:
            raise TaxonomyMappingError(
                f"Category '{category_id}' is not an authorized restricted category "
                f"for '{canonical_domain}'."
            )
        meta = restricted_cats[cat_norm]
        expected_queue = meta.get("restricted_review_queue")
        if expected_queue and expected_queue != canonical_ws:
            raise TaxonomyMappingError(
                f"Category '{cat_norm}' requires workspace '{expected_queue}', "
                f"not '{canonical_ws}'."
            )
        return ResolvedCanonicalTaxonomy(
            domain_id=canonical_domain,
            workspace_id=canonical_ws,
            category_id=cat_norm,
            sub_cohort_tag=inferred_sub,
            is_restricted=True,
            empirical_prediction_ready=False,
            category_prediction_readiness_note=(
                f"Safeguarding category '{cat_norm}' "
                f"readiness='{meta['classification_readiness']}'; "
                "must abstain ('UNAVAILABLE') without validated operational training data."
            ),
            taxonomy_version=tax["taxonomy_version"],
        )

    allowed_general_cats = {"PROPERTY_THEFT_OTHER", "SENIOR_CITIZENS", "UNCLASSIFIED"}
    if cat_norm not in allowed_general_cats:
        raise TaxonomyMappingError(
            f"Category '{category_id}' is unsupported under '{canonical_domain}'."
        )
    if inferred_sub == "SENIOR_CITIZENS" and canonical_domain != "GENERAL_GRIEVANCES":
        raise TaxonomyMappingError("SENIOR_CITIZENS cohort must map under GENERAL_GRIEVANCES.")

    return ResolvedCanonicalTaxonomy(
        domain_id=canonical_domain,
        workspace_id=canonical_ws,
        category_id=cat_norm,
        sub_cohort_tag=inferred_sub,
        is_restricted=False,
        empirical_prediction_ready=False,
        category_prediction_readiness_note=(
            f"General/Property category '{cat_norm}' (cohort={inferred_sub or 'STANDARD'}) "
            "has distinct statutory/operational horizons and awaits T11 validation."
        ),
        taxonomy_version=tax["taxonomy_version"],
    )


def resolve_location_and_priors(
    registry: VersionedBenchmarkRegistry,
    *,
    domain_id: CanonicalDomainLiteral,
    jurisdiction_tier: Literal["STATE_UT", "METRO_CITY"],
    location_name: str,
    state_hint: str | None = None,
    allow_tier_aggregate_fallback: bool = False,
) -> ResolvedLocationPriors:
    """Resolve normalized location priors cleanly without conflating police & court stats."""
    pri = registry.domain_priors[domain_id]
    cleaned_input = location_name.replace(" *", "").strip()
    lowered = cleaned_input.lower()
    if not cleaned_input:
        raise MissingGeographyError("Location name must be non-empty.")

    if lowered in AMBIGUOUS_INDIAN_CITIES:
        valid_states = AMBIGUOUS_INDIAN_CITIES[lowered]
        if not state_hint or state_hint.strip() not in valid_states:
            raise AmbiguousGeographyError(
                f"City '{cleaned_input}' is ambiguous across states {valid_states}; "
                "explicit state_hint disambiguation is required."
            )
        state_clean = state_hint.strip()
        candidate_city_key = f"{cleaned_input.title()} ({state_clean})"
    else:
        state_clean = state_hint.replace(" *", "").strip() if state_hint else None
        candidate_city_key = cleaned_input

    if jurisdiction_tier == "METRO_CITY":
        if candidate_city_key in pri.police_city_pendency_pct:
            inferred_state = (
                candidate_city_key.split("(")[-1].rstrip(")")
                if "(" in candidate_city_key
                else state_clean
            )
            return ResolvedLocationPriors(
                normalized_location_key=candidate_city_key,
                resolved_state=inferred_state,
                jurisdiction_tier=jurisdiction_tier,
                police_pendency_prior_pct=pri.police_city_pendency_pct[candidate_city_key],
                court_pendency_prior_pct=pri.court_pendency_metro_pct,
                recovery_rate_prior_pct=(
                    pri.recovery_state_pct.get(inferred_state, pri.recovery_rate_all_india_pct)
                    if inferred_state
                    else pri.recovery_rate_all_india_pct
                ),
                prior_resolution_basis="EXACT_CITY",
            )
        if lowered in CANONICAL_CITY_ALIASES:
            alias_key, alias_state = CANONICAL_CITY_ALIASES[lowered]
            if state_clean and state_clean.lower() != alias_state.lower():
                raise AmbiguousGeographyError(
                    f"Provided state_hint '{state_clean}' conflicts with '{alias_key}'."
                )
            if alias_key in pri.police_city_pendency_pct:
                return ResolvedLocationPriors(
                    normalized_location_key=alias_key,
                    resolved_state=alias_state,
                    jurisdiction_tier=jurisdiction_tier,
                    police_pendency_prior_pct=pri.police_city_pendency_pct[alias_key],
                    court_pendency_prior_pct=pri.court_pendency_metro_pct,
                    recovery_rate_prior_pct=pri.recovery_state_pct.get(
                        alias_state, pri.recovery_rate_all_india_pct
                    ),
                    prior_resolution_basis="EXACT_CITY",
                )
        if allow_tier_aggregate_fallback and pri.police_pendency_metro_pct is not None:
            return ResolvedLocationPriors(
                normalized_location_key=cleaned_input,
                resolved_state=state_clean,
                jurisdiction_tier=jurisdiction_tier,
                police_pendency_prior_pct=pri.police_pendency_metro_pct,
                court_pendency_prior_pct=pri.court_pendency_metro_pct,
                recovery_rate_prior_pct=pri.recovery_rate_all_india_pct,
                prior_resolution_basis="TIER_AGGREGATE_FALLBACK",
                explicit_missingness_note=(
                    f"City-level police pendency unavailable for '{cleaned_input}' "
                    f"in '{domain_id}'; using national metro aggregate explicitly."
                ),
            )
        raise MissingGeographyError(
            f"Unknown or unmapped metro city '{cleaned_input}' for domain '{domain_id}'."
        )

    # STATE_UT resolution
    state_match = next(
        (k for k in pri.police_state_pendency_pct if k.lower() == lowered), None
    )
    if state_match is not None:
        return ResolvedLocationPriors(
            normalized_location_key=state_match,
            resolved_state=state_match,
            jurisdiction_tier=jurisdiction_tier,
            police_pendency_prior_pct=pri.police_state_pendency_pct[state_match],
            court_pendency_prior_pct=pri.court_state_pendency_pct.get(
                state_match, pri.court_pendency_all_india_pct
            ),
            recovery_rate_prior_pct=pri.recovery_state_pct.get(
                state_match, pri.recovery_rate_all_india_pct
            ),
            prior_resolution_basis="EXACT_STATE",
        )

    # Child Protection has court_state_pendency_pct ONLY (no police_state_pendency_pct!)
    court_match = next((k for k in pri.court_state_pendency_pct if k.lower() == lowered), None)
    if court_match is not None:
        return ResolvedLocationPriors(
            normalized_location_key=court_match,
            resolved_state=court_match,
            jurisdiction_tier=jurisdiction_tier,
            police_pendency_prior_pct=None,
            court_pendency_prior_pct=pri.court_state_pendency_pct[court_match],
            recovery_rate_prior_pct=None,
            prior_resolution_basis="MISSING",
            explicit_missingness_note=(
                f"State police pendency unavailable for '{domain_id}' in '{court_match}'; "
                "court pendency returned separately without substitution."
            ),
        )

    if allow_tier_aggregate_fallback and (
        pri.police_pendency_all_india_pct is not None
        or pri.court_pendency_all_india_pct is not None
    ):
        has_pol = pri.police_pendency_all_india_pct is not None
        basis: PriorResolutionBasisLiteral = (
            "TIER_AGGREGATE_FALLBACK" if has_pol else "MISSING"
        )
        return ResolvedLocationPriors(
            normalized_location_key=cleaned_input,
            resolved_state=cleaned_input,
            jurisdiction_tier=jurisdiction_tier,
            police_pendency_prior_pct=pri.police_pendency_all_india_pct,
            court_pendency_prior_pct=pri.court_pendency_all_india_pct,
            recovery_rate_prior_pct=pri.recovery_rate_all_india_pct,
            prior_resolution_basis=basis,
            explicit_missingness_note=(
                f"Fallback to national aggregate for unknown state '{cleaned_input}'."
            ),
        )
    raise MissingGeographyError(
        f"Unknown State/UT '{cleaned_input}' for domain '{domain_id}'."
    )
