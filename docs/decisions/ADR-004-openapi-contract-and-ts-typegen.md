# ADR-004: FastAPI OpenAPI Authoritative Contract & TypeScript Typegen

- **Status**: Accepted (D01)
- **Context**: Two developers working concurrently on Dashboards A and B risk frontend/backend type drift if TypeScript interfaces and Pydantic schemas are maintained manually.
- **Decision**: Treat FastAPI's generated OpenAPI 3.1 schema (`/api/v1/`) as the single authoritative contract once backend endpoints are implemented (`D03`–`D05`), generating `frontend/src/shared/api/types.generated.ts` automatically and enforcing zero-diff checks in CI.
- **Consequences**: Eliminates manual type duplication; requires coordinated backend-first PRs when `/api/v1/` schemas change.
