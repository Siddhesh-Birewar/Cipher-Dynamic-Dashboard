# CIPHER Consolidated Timeline & Audit Specification (B08)

## 1. Consolidated Case Timeline (`M18`)
- Endpoint: `GET /api/v1/grievances/{grievance_id}/timeline/consolidated`
- **Single-Truth Consolidation:** Dynamically aggregates existing authoritative sources without duplicating tables:
  - Case registration (`grievances.submitted_at`)
  - Canonical workflow & assignment transitions (`case_timeline_events`)
  - Lifecycle observations (`grievance_lifecycle_events`)
  - B06 SLA events & escalations (`case_sla_events`, `case_sla_escalations`)
  - B07 investigation tasks & resolution proposals (`case_investigation_tasks`, `case_resolution_proposals`)
  - B08 citizen communications & responses (`case_communication_messages`)
- **Visibility Filtering:** Supports `visibility_scope=OFFICER_INTERNAL | CITIZEN_SAFE` and optional `category` filter, applied **strictly before** computing `total`, `page`, and `has_next`. Internal officer notes, internal drafts, lifecycle/SLA internals, and unapproved resolution proposals are stripped from `CITIZEN_SAFE`.
- Deterministic sort order: `(occurred_at DESC, event_id DESC)`.

## 2. Case Audit History (`M19`)
- Endpoint: `GET /api/v1/grievances/{grievance_id}/audit`
- **Atomic Persistence & Diffs:** `case_audit_entries` is written inside the exact database transaction as each mutation, recording `actor_id`, `actor_role`, `event_type`, `target_resource`, sanitized `previous_value_json` / `updated_value_json`, `reason`, `correlation_id`, `relevant_record_version`, and `source_provenance`.
- **PII & Secret Hygiene:** `sanitize_audit_payload()` strips `password`, `token`, `secret`, `csrf`, `cookie`, `body`, `original_body`, `translated_body`, `phone`, `email`, and `authorized_contact` before persisting.
- **Practical Tamper-Evidence:** Each grievance maintains sequential `sequence_number` (`uq_case_audit_grievance_seq`) and SHA-256 linkage (`prev_entry_hash -> entry_hash`). `GET /audit` verifies the entire chain at read time (`chain_verified: bool`).
- **Operational Honesty:** Application-level hash chaining detects accidental or unchained edits, but **is not cryptographic immutability by itself**; production deployments must enforce PostgreSQL `REVOKE UPDATE, DELETE` permissions on `case_audit_entries` and `audit_logs` for the application DB role.
