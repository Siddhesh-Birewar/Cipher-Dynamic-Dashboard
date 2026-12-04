# ADR-003: Standard PostgreSQL + JSONB First (Deferred Extensions)

- **Status**: Accepted (D01)
- **Context**: Reference `CIPHER` Phase 1 specs included `pgvector`, `Redis`, and `MinIO` immediately, while D01 constraints prioritize standard PostgreSQL + JSONB and defer `pgvector`, `PostGIS`, `Redis`, `Ollama`, `LangGraph`, ML, and OCR infra.
- **Decision**: Implement `D03`–`D06` using **standard PostgreSQL 16 + JSONB** and Alembic migrations, keeping core grievance fields relational and dynamic domain fields in `dynamic_fields_json`. Defer `pgvector`, `PostGIS`, `Redis`, and external ML/OCR workers to `D08+`/`T-series`.
- **Consequences**: Fast, reliable local Docker Compose and CI database startup during foundation phases; embedding/geospatial extensions add cleanly via future Alembic migrations.
