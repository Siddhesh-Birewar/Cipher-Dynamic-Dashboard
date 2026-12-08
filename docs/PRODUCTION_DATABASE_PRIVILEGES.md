# Production PostgreSQL 16 Privilege & Hardening Blueprint

> [!IMPORTANT]
> **Documentation-Only Governance Blueprint:** Do **NOT** execute destructive `REVOKE` or role drops on shared developer container `cipher_postgres_dev` (`cipher_dev` local superuser/owner for tests & Alembic). Apply these SQL controls during staging/production infrastructure provisioning (`B11` / Deployment).

## 1. Least-Privilege Role Separation Model
Production PostgreSQL 16 (`Alembic 0010_case_comm_timeline_audit`, `30` application tables + `alembic_version`) must separate schema ownership from runtime DML and read-only compliance auditing:

| Database Role | Intended Caller | Permitted Operations | Explicitly Prohibited |
|---|---|---|---|
| `cipher_migrator` | CI / release migration job (`alembic upgrade head` only) | `CREATE`, `ALTER`, `DROP`, table ownership during deploy window | Runtime FastAPI web traffic |
| `cipher_app` | FastAPI backend runtime pool | `SELECT`, `INSERT`, `UPDATE`, `DELETE` on mutable operational tables; `SELECT`, `INSERT` ONLY on append-only audit/lifecycle/event logs | DDL (`CREATE`/`DROP`/`ALTER`), `UPDATE`/`DELETE` on audit & immutable history tables |
| `cipher_readonly_audit` | Compliance / BI audit exporter | `SELECT` on non-secret views/tables (excluding raw session/token columns if stored) | Any `INSERT`, `UPDATE`, `DELETE`, DDL |

---

## 2. Reference Provisioning SQL (Staging / Production Target)
```sql
-- 1. Create non-superuser roles (inject secrets via vault/KMS at deploy time)
CREATE ROLE cipher_migrator WITH LOGIN NOINHERIT PASSWORD '<MANAGED_MIGRATOR_SECRET>';
CREATE ROLE cipher_app WITH LOGIN NOINHERIT PASSWORD '<MANAGED_APP_SECRET>';
CREATE ROLE cipher_readonly_audit WITH LOGIN NOINHERIT PASSWORD '<MANAGED_AUDIT_SECRET>';

-- 2. Lock down public schema creation
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO cipher_migrator, cipher_app, cipher_readonly_audit;
GRANT CREATE ON SCHEMA public TO cipher_migrator;

-- 3. Default runtime DML on application tables
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO cipher_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO cipher_app;

-- 4. Enforce append-only immutability on compliance & hash-chained audit logs
REVOKE UPDATE, DELETE, TRUNCATE ON TABLE
    audit_logs,
    case_audit_entries,
    case_timeline_events,
    grievance_lifecycle_events,
    case_sla_events,
    priority_override_logs,
    ai_review_events
FROM cipher_app;

-- Optional defense-in-depth trigger preventing accidental superuser updates in audit logs:
-- CREATE FUNCTION prevent_audit_mutation() RETURNS trigger AS $$
-- BEGIN RAISE EXCEPTION 'Audit tables are strictly append-only'; END;
-- $$ LANGUAGE plpgsql;
-- CREATE TRIGGER trg_no_update_delete_case_audit
--   BEFORE UPDATE OR DELETE ON case_audit_entries
--   FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation();

-- 5. Evidence attachments retain ON DELETE RESTRICT foreign keys in 0005+;
-- further guard storage immutability by revoking DELETE on released evidence:
REVOKE DELETE ON TABLE evidence_attachments, evidence_ocr_records FROM cipher_app;

-- 6. Read-only audit role
GRANT SELECT ON ALL TABLES IN SCHEMA public TO cipher_readonly_audit;
```

## 3. Application & PostgreSQL Defense-in-Depth Alignment
- **Hash-Chain Verification:** Application-level SHA-256 hash chaining (`case_audit_entries`) detects tampering on read (`chain_verified=true/false`), while revoking `UPDATE`/`DELETE`/`TRUNCATE` from `cipher_app` enforces database-level write-once immutability.
- **Connection & Pool Hardening (Staging/Prod):** Require `sslmode=verify-full`, set `statement_timeout = '15000'` (`15s`) and `lock_timeout = '5000'` (`5s`) on `cipher_app` role defaults, and bind FastAPI worker connections through PgBouncer (`transaction` pooling compatible — verified stateless queries across B01–B10-A).
- **Row-Level Security (Optional Defense-in-Depth):** If database-session tenant/jurisdiction variables (`SET LOCAL app.current_jurisdiction_id`, `SET LOCAL app.sensitive_clearance`) are added post-B11, PostgreSQL RLS policies on `grievances` can backstop FastAPI's existing SQL-level RBAC/ABAC predicates.
