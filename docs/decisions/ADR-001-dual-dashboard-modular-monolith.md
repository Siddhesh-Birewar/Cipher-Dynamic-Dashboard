# ADR-001: Unified Dual-Dashboard Modular Monolith

- **Status**: Accepted (D01)
- **Context**: CIPHER requires Dashboard A (Administrator, teammate-owned) and Dashboard B (Individual Case Intelligence, user-owned) sharing authentication, design system, schemas, lifecycle, permissions, and live synchronization.
- **Decision**: Build **one modular monolith application** (`frontend/` React+TS + `backend/` FastAPI) with strict feature/module boundaries (`admin-dashboard` vs `case-dashboard`; `api/v1/admin` vs `api/v1/case_intel`) over shared core modules, rather than microservices or separate apps.
- **Consequences**: Eliminates cross-service auth/schema drift and Kubernetes overhead; requires CODEOWNERS and coordinated PRs on shared paths.
