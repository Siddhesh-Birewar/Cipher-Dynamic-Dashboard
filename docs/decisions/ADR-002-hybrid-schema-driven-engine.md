# ADR-002: Hybrid Schema-Driven and AI-Assisted Rendering Engine

- **Status**: Accepted (D01)
- **Context**: CIPHER must support multiple grievance domains (beyond Cybercrime) and all 22 Individual Case Intelligence modules without duplicating frontend apps per domain.
- **Decision**: Render domain fields, widgets, workflows, and actions through a typed React component registry (`frontend/src/engine/`) governed by backend-validated configs (`shared/configs/`), with V1.1 backward-compatible extensions planned in `D05` and a guaranteed generic fallback config (`CASE-M05-06`). AI outputs populate validated DTOs only.
- **Consequences**: Prevents arbitrary code/SQL execution and per-domain app sprawl; requires strict config schema versioning (`PROP-01` pending approval).
