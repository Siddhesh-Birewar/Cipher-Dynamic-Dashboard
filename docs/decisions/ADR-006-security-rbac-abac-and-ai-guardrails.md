# ADR-006: Server-Side RBAC/ABAC Enforcement & AI Untrusted-Data Boundary

- **Status**: Accepted (D01)
- **Context**: CIPHER handles sensitive domains (`WOMEN_SAFETY`, `CHILD_PROTECTION`, `SENSITIVE_CONTENT_REVIEW`), PII, and a public GitHub repository.
- **Decision**: Enforce RBAC + ABAC (`access_policies`, workspace clearance, jurisdiction, ownership) on every backend endpoint, field projection, download, and export; isolate mock auth (`D04`) from production auth (`PROP-15`); treat all AI outputs as untrusted data prohibiting autonomous sensitive actions (`M14-07`); and enforce allowlist-only public-repo hygiene.
- **Consequences**: Prevents client-side authorization bypass and PII leaks; adds explicit policy checks and immutable `audit_logs` (`M19`) to every consequential action.
